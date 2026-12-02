# Truyền biến đầu vào bằng --extra-vars

## Mục tiêu bài học

Sau khi hoàn thành bài học thuộc chương **Playbook**, bạn có thể:

- Giải thích `--extra-vars` (viết tắt `-e`) dùng để truyền giá trị cho playbook tại thời điểm thực thi, không cần chỉnh sửa mã nguồn mỗi lần chạy.
- Truyền biến qua ba dạng phổ biến: chuỗi `key=value`, đối tượng JSON và tệp YAML/JSON với tiền tố `@`.
- Phân biệt kiểu dữ liệu **chuỗi**, **số**, **boolean**, **list** và **dictionary** khi chọn dạng đầu vào.
- Hiểu vì sao extra vars có **độ ưu tiên cao nhất trong hệ thống biến Ansible** và nhận biết những cấu hình bị ghi đè ngoài dự kiến.
- Kiểm tra, giới hạn và xác thực giá trị đầu vào để playbook hoạt động dự đoán được.
- Tránh đưa mật khẩu hoặc token trực tiếp lên dòng lệnh; kết hợp Ansible Vault và quản lý bí mật phù hợp.
- Kiểm tra cú pháp, tập host và khả năng thay đổi trước khi triển khai cho nhiều máy.

Trong module Ansible về tự động hóa cấu hình hạ tầng, cùng một playbook có thể được dùng cho `dev`, `staging` và `production`, hoặc triển khai những phiên bản ứng dụng khác nhau. `--extra-vars` cung cấp một cách **truyền tham số cho từng lần chạy**, trong khi inventory xác định máy đích, roles/collections tổ chức nghiệp vụ, Jinja2 chèn các giá trị vào template và Vault bảo vệ bí mật.

## 1. --extra-vars hoạt động như thế nào?

Playbook là định nghĩa tác vụ; biến là dữ liệu giúp tác vụ hoạt động theo một ngữ cảnh cụ thể. Khi gọi:

```bash
ansible-playbook -i inventory.ini site.yml \
  --extra-vars 'deploy_env=staging release_version=1.4.2'
```

Ansible nạp biến `deploy_env` và `release_version` cho lượt thực thi đó. Trong playbook hoặc template Jinja2 có thể truy cập bằng cú pháp `{{ deploy_env }}` và `{{ release_version }}`.

```text
                      Các giá trị đầu vào
                   -e, -e @file, CI/CD
                              |
                              v
Inventory --------> ansible-playbook <-------- Playbook / roles
(host, group, vars)             |
                               v
                     Hợp nhất và giải quyết
                       độ ưu tiên biến
                               |
                               v
                  Render Jinja2, chạy task trên
                  những host được chọn
```

**Ba điểm cần nhớ:**

1. Extra vars chỉ tồn tại trong **lượt chạy hiện tại**; chúng không tự lưu ngược vào inventory hoặc playbook.
2. Truyền biến không có nghĩa Ansible tự đổi cấu hình. Playbook phải **tham chiếu đến biến đó** thì nó mới ảnh hưởng đến tác vụ tương ứng.
3. Giá trị extra vars có ưu tiên cao khi Ansible giải quyết **biến cùng tên**. Dùng sai tên biến hoặc sai kiểu có thể gây lỗi hoặc ghi đè cấu hình có sẵn.

Có thể truyền nhiều biến trong cùng một `-e`, hoặc cung cấp `-e` nhiều lần. Cách đọc và kiểu dữ liệu sẽ khác tùy định dạng.

## 2. Chuẩn bị ví dụ tự chứa: inventory và playbook kiểm tra biến

Đầu tiên, tạo inventory thử nghiệm `inventory.ini`:

```ini
[lab]
lab01 ansible_host=192.0.2.10 ansible_user=deploy
lab02 ansible_host=192.0.2.11 ansible_user=deploy
```

Dải địa chỉ `192.0.2.0/24` dùng cho tài liệu. Những ví dụ đầu tiên chỉ sử dụng `assert` và `debug` để kiểm tra dữ liệu, chưa cấu hình máy đích. Inventory vẫn cần hợp lệ để Ansible chọn được host.

Tạo playbook `inspect-vars.yml`:

```yaml
---
- name: Hien thi va xac thuc bien dau vao
  hosts: lab
  gather_facts: false

  vars:
    app_name: sample-api
    deploy_env: dev
    release_version: "0.1.0"
    replicas: 1

  tasks:
    - name: Kiem tra gia tri truyen vao
      ansible.builtin.assert:
        that:
          - app_name is string
          - app_name is match('^[a-z][a-z0-9-]{1,31}$')
          - deploy_env in ['dev', 'staging', 'production']
          - release_version is match('^[0-9]+[.][0-9]+[.][0-9]+$')
          - (replicas | string) is match('^[0-9]+$')
          - (replicas | int) >= 1
          - (replicas | int) <= 10
        fail_msg: "Bien dau vao khong hop le. Kiem tra ten, phien ban va replicas."

    - name: In cac bien khong nhay cam
      ansible.builtin.debug:
        msg:
          - "app_name={{ app_name }}"
          - "deploy_env={{ deploy_env }}"
          - "release_version={{ release_version }}"
          - "replicas={{ replicas }}"
          - "replicas_type={{ replicas | type_debug }}"
```

Giá trị trong khối `vars` là mặc định **ở cấp play**, để playbook có thể chạy với bộ dữ liệu hợp lệ mà chưa cần extra vars. Các biểu thức `assert` đóng vai trò giới hạn đầu vào. Ví dụ, `replicas` phải biểu diễn một số nguyên dương trong khoảng 1–10; `release_version` có dạng `1.4.2`.

Chạy với mặc định:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml
```

Trong ví dụ này, `assert` và `debug` là các action không thay đổi máy đích; chúng không thực hiện cài đặt, sửa tệp hoặc restart dịch vụ. Các ví dụ ở phần sau áp dụng lại cùng playbook để so sánh cách truyền giá trị.

## 3. Cách 1: truyền key=value trực tiếp

Dạng đơn giản nhất là một chuỗi chứa các cặp `tên=giá trị`, phân tách bằng khoảng trắng:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e 'app_name=orders deploy_env=staging release_version=1.4.2 replicas=3'
```

Cú pháp đầy đủ tương đương:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  --extra-vars 'app_name=orders deploy_env=staging release_version=1.4.2 replicas=3'
```

Một số đặc điểm:

| Biểu thức | Giá trị Ansible nhận từ dạng `key=value` | Điểm cần chú ý |
| --- | --- | --- |
| `app_name=orders` | Chuỗi `"orders"` | Phù hợp với tên ứng dụng |
| `deploy_env=staging` | Chuỗi `"staging"` | Phù hợp với tên môi trường |
| `replicas=3` | **Chuỗi `"3"`** | Không tự chuyển thành số nguyên |
| `enabled=false` | **Chuỗi `"false"`** | Không phải boolean `false` |
| `port=8080` | Chuỗi `"8080"` | Cần chuyển kiểu khi tính toán |

Đặc biệt, **các giá trị `key=value` được hiểu là chuỗi**. Ví dụ, `replicas=3` có thể vượt qua phép kiểm tra `(replicas | int) >= 1` trong playbook nhưng `type_debug` sẽ cho biết đây là `str`, thay vì `int` như giá trị được truyền bằng JSON/YAML.

Nếu một giá trị chứa dấu cách, dấu bằng hoặc ký tự đặc biệt, cần lưu ý **hai lớp phân tích cú pháp**: shell của máy chạy lệnh và bộ phân tích extra vars của Ansible. Cách tránh nhầm lẫn dễ nhất là chuyển sang tệp YAML/JSON ở mục 5 thay vì ghép nhiều lớp dấu nháy trên CLI.

**Cảnh báo về boolean:** Không dùng `-e 'enabled=false'` rồi kiểm tra bằng điều kiện `when: enabled` và cho rằng nó sẽ là `false`. Chuỗi không rỗng thường được xem là truthy trong Jinja. Hãy dùng JSON/YAML để giữ kiểu boolean và xác thực kiểu khi cần.

## 4. Cách 2: truyền đối tượng JSON trên CLI

Khi cần kiểu dữ liệu thực sự như số, boolean, list hoặc dictionary, dùng đối tượng JSON:

```bash
# Ví dụ dành cho shell POSIX như bash/zsh
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e '{"app_name":"orders","deploy_env":"staging","release_version":"1.4.2","replicas":3}'
```

Với định dạng này, `replicas` là **số nguyên**, nên `type_debug` thường trả về `int`. Có thể mở rộng JSON để truyền danh sách và cấu trúc lồng nhau:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e '{"app_name":"orders","deploy_env":"staging","release_version":"1.4.2","replicas":3,"feature_enabled":false,"zones":["zone-a","zone-b"],"labels":{"tier":"api","owner":"platform"}}'
```

| Dạng JSON | Ví dụ | Kiểu dữ liệu kỳ vọng |
| --- | --- | --- |
| String | `"release_version":"1.4.2"` | Chuỗi |
| Number | `"replicas":3` | Số nguyên |
| Boolean | `"feature_enabled":false` | Boolean |
| Array | `"zones":["zone-a","zone-b"]` | List |
| Object | `"labels":{"tier":"api"}` | Dictionary |

Trong JSON, tên khóa và giá trị chuỗi cần dùng dấu nháy kép. `true`, `false` và `null` là literal JSON, không đặt trong dấu nháy nếu muốn giữ kiểu.

**Khác biệt giữa các shell:** Ví dụ JSON đặt trong dấu nháy đơn thường thuận tiện trên bash/zsh. PowerShell trên Windows có quy tắc truyền dấu nháy đến chương trình ngoài khác nhau tùy phiên bản; cách phù hợp và dễ kiểm tra nhất khi làm việc đa nền tảng là **lưu dữ liệu vào tệp YAML/JSON rồi sử dụng `-e @file`**. Không sao chép một chuỗi nhiều dấu nháy từ bash sang PowerShell mà chưa kiểm tra kết quả.

## 5. Cách 3: truyền tệp YAML hoặc JSON với @

Đây thường là cách dễ bảo trì nhất khi có nhiều biến, kiểu dữ liệu phức tạp hoặc cần dùng chung bộ tham số cho một môi trường.

Cấu trúc gợi ý:

```text
ansible-project/
├── inventory.ini
├── inspect-vars.yml
└── vars/
    ├── staging.yml
    └── production.json
```

Tạo `vars/staging.yml`:

```yaml
app_name: orders
deploy_env: staging
release_version: "1.4.2"
replicas: 3

feature_enabled: false

zones:
  - zone-a
  - zone-b

labels:
  tier: api
  owner: platform
```

Gọi Ansible:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  --extra-vars @vars/staging.yml
```

Dấu `@` ở đây mang nghĩa **đọc biến từ tệp được chỉ định**. Nó không phải ký hiệu cú pháp YAML và không cần xuất hiện trong nội dung tệp. Ansible nạp các khóa cấp cao nhất của tài liệu YAML làm tên biến cho lượt chạy.

Có thể dùng JSON tương đương, ví dụ `vars/production.json`:

```json
{
  "app_name": "orders",
  "deploy_env": "production",
  "release_version": "1.5.0",
  "replicas": 5,
  "feature_enabled": true,
  "zones": ["zone-a", "zone-b"],
  "labels": {
    "tier": "api",
    "owner": "platform"
  }
}
```

Chạy:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e @vars/production.json
```

Cách truyền qua tệp có các ưu điểm:

- Kiểu dữ liệu YAML/JSON rõ ràng, dễ tránh lỗi `"false"` là chuỗi.
- Cấu hình cho mỗi môi trường có thể được review cùng mã nguồn và kiểm thử trước triển khai.
- Giảm lỗi escape ký tự trong shell và giúp lệnh ngắn, dễ tự động hóa.
- Có thể phối hợp với **Ansible Vault** để bảo vệ dữ liệu bí mật.

Chú ý về YAML: `release_version: "1.4.2"` được đặt trong dấu nháy để khẳng định là chuỗi; với các giá trị dễ gây hiểu nhầm kiểu như `yes`, `no`, `on`, `off` hoặc số bắt đầu bằng số 0, hãy khai báo kiểu có chủ đích. Tệp được chọn cần chứa **mapping/dictionary** ở cấp cao nhất, không phải một list thuần.

## 6. Truyền nhiều nguồn extra vars trong cùng một lần chạy

Bạn có thể phối hợp tệp mặc định của môi trường và giá trị thay đổi riêng trong một lần chạy:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e @vars/staging.yml \
  -e 'release_version=1.4.3'
```

`release_version` cuối cùng trở thành `"1.4.3"` vì nguồn extra vars sau ghi đè cùng tên biến trong nguồn trước. Các biến khác trong `vars/staging.yml` vẫn được cung cấp.

Đối với kiểu dữ liệu, sự khác biệt có ý nghĩa. So sánh:

```bash
# replicas trở thành chuỗi
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e @vars/staging.yml -e 'replicas=4'

# replicas giữ kiểu số nguyên của JSON
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e @vars/staging.yml -e '{"replicas":4}'
```

Cả hai ví dụ đều có thể vượt qua `assert` do playbook đã chuyển `replicas | int` trước khi so sánh, nhưng kiểu thực tế khác nhau. Nếu module đích hoặc template cần kiểu số nguyên/boolean, nên truyền đúng kiểu ngay từ nguồn.

Với dictionary lồng nhau, **đừng dựa vào việc các khóa con luôn được trộn sâu** khi xuất hiện trùng tên ở nhiều nguồn. Hành vi kết hợp phụ thuộc các quy tắc hợp nhất biến và cấu hình như `hash_behaviour`; mặc định nên thiết kế với kỳ vọng một giá trị dictionary cùng tên có thể **bị thay thế**. Xem giá trị hiệu lực của toàn bộ dictionary trước khi áp dụng.

Để tránh kết quả khó đoán, hãy chọn chính sách rõ ràng: một tệp làm bộ tham số môi trường, và chỉ một số biến được cho phép ghi đè trong mỗi lần triển khai.

## 7. Extra vars có độ ưu tiên cao nhất

Ansible tổng hợp biến từ nhiều nơi: role defaults, inventory, `group_vars`, `host_vars`, vars của play, task, facts, `set_fact`, biến của role và extra vars. Trong hệ thống **variable precedence**, extra vars nằm ở mức cao nhất.

Minh họa:

```text
                       ĐỘ ƯU TIÊN CAO HƠN
             ┌─────────────────────────────────────┐
             │ --extra-vars / -e                   │
             ├─────────────────────────────────────┤
             │ Những cấp biến trong playbook       │
             │ (task/role/include_vars/set_fact...)│
             ├─────────────────────────────────────┤
             │ Biến inventory của host, group      │
             ├─────────────────────────────────────┤
             │ Role defaults và các giá trị thấp   │
             └─────────────────────────────────────┘
                       ĐỘ ƯU TIÊN THẤP HƠN
```

Sơ đồ chỉ thể hiện quan hệ khái quát. Thứ tự đầy đủ giữa các loại biến trung gian phức tạp hơn; xem tài liệu chính thức khi gặp xung đột cụ thể.

Ví dụ playbook `inspect-vars.yml` đã khai báo:

```yaml
vars:
  deploy_env: dev
  replicas: 1
```

Nếu chạy:

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e '{"deploy_env":"production","replicas":5}'
```

thì giá trị quan sát được là `production` và `5`, vì extra vars ghi đè các biến cùng tên trong play.

Hãy xét inventory có dòng:

```ini
[lab:vars]
deploy_env=dev
```

Giá trị `deploy_env=production` từ `-e` vẫn có ưu tiên cao hơn biến group. Tương tự, một task cố gọi `set_fact` để gán lại cùng tên cũng không thể làm extra var đó mất hiệu lực trong lượt chạy.

### Không nhầm biến với keyword hoặc module argument

Extra vars có ưu tiên cao nhất **trong các nguồn biến**. Nó không tự thay thế mọi giá trị hằng được khai báo trực tiếp như module argument:

```yaml
- name: Vi du tham so co dinh
  ansible.builtin.debug:
    msg: "Chuoi co dinh"
```

Dù truyền `-e 'message=Gia tri moi'`, chuỗi `"Chuoi co dinh"` vẫn được in vì task không tham chiếu `message`. Muốn dữ liệu đầu vào tham gia, playbook phải dùng biểu thức:

```yaml
- name: Vi du tham so nhan bien
  ansible.builtin.debug:
    msg: "{{ message }}"
```

Ngoài ra, extra vars với tên đặc biệt như `ansible_user`, `ansible_connection` hoặc `ansible_become` có thể ảnh hưởng **thông số kết nối hoặc nâng quyền** khi Ansible giải quyết biến kết nối. Vì vậy, chỉ cho phép những tên tham số nghiệp vụ được thiết kế từ trước, tránh chuyển mù quáng toàn bộ dữ liệu bên ngoài sang `-e`.

Nguồn: [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html) và [General precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html).

## 8. Xác thực biến đầu vào trước khi thay đổi hệ thống

**Extra vars là dữ liệu đầu vào, không phải dữ liệu đã được kiểm chứng.** Một pipeline CI/CD hoặc một người vận hành có thể nhập nhầm môi trường, phiên bản hoặc số lượng instance.

Ví dụ một playbook triển khai có thể yêu cầu biến `release_version` được cung cấp rõ ràng:

```yaml
---
- name: Xac nhan tham so trien khai
  hosts: lab
  gather_facts: false

  tasks:
    - name: Kiem tra bien bat buoc da duoc cung cap
      ansible.builtin.assert:
        that:
          - release_version is defined
          - deploy_env is defined
        fail_msg: "Can cung cap release_version va deploy_env."

    - name: Xac nhan pham vi gia tri
      ansible.builtin.assert:
        that:
          - deploy_env in ['dev', 'staging', 'production']
          - release_version is match('^[0-9]+[.][0-9]+[.][0-9]+$')
        fail_msg: "Gia tri release_version hoac deploy_env khong hop le."
```

Khi nhập thiếu biến:

```bash
ansible-playbook -i inventory.ini validate-input.yml \
  -e 'release_version=1.4.2'
```

Task kiểm tra biến bắt buộc sẽ thất bại trước khi thực hiện bước cấu hình. Khi cung cấp đủ:

```bash
ansible-playbook -i inventory.ini validate-input.yml \
  -e '{"release_version":"1.4.2","deploy_env":"staging"}'
```

Playbook đi qua bước `assert` (với điều kiện hợp lệ).

**Tại sao tách hai task?** Bước đầu kiểm tra `is defined`, giúp tránh đánh giá biểu thức sử dụng một biến chưa tồn tại. Trong playbook thực tế, có thể thêm xác thực số nguyên, định dạng URL, tên thư mục và danh sách giá trị được phép trước những tác vụ thay đổi trạng thái.

Nếu cần phân biệt một giá trị boolean thật với chuỗi, có thể yêu cầu đúng kiểu:

```yaml
- name: Kiem tra feature_enabled la boolean
  ansible.builtin.assert:
    that:
      - feature_enabled is boolean
    fail_msg: "feature_enabled phai la true/false cua JSON hoac YAML."
```

Khi đó, `-e 'feature_enabled=false'` không đạt, còn `-e '{"feature_enabled":false}'` hoặc `-e @vars/staging.yml` sẽ phù hợp.

### Kiểm tra tham số trước khi dùng với shell và Jinja2

Giả sử một task dự định truyền `app_name` vào lệnh hệ thống. Nếu dùng `shell: "some-tool {{ app_name }}"` mà chưa xác thực, đầu vào có ký tự điều khiển shell có thể gây tác dụng ngoài ý muốn.

Ưu tiên module có tham số cấu trúc hoặc `ansible.builtin.command` với `argv`:

```yaml
- name: Vi du truyen tham so cho chuong trinh
  ansible.builtin.command:
    argv:
      - /usr/bin/printf
      - "%s\n"
      - "{{ app_name }}"
  register: app_name_output
  changed_when: false
```

Đây là ví dụ minh họa cách truyền đối số như một phần tử riêng, không yêu cầu shell phân tích chuỗi. Với công việc thực tế, vẫn cần xác thực tên ứng dụng và chọn module chuyên dụng nếu có thể. Không cho phép người dùng bất kỳ truyền tên module hoặc toàn bộ lệnh hệ thống chỉ qua biến extra vars.

## 9. Dùng extra vars để chọn môi trường và giới hạn host

Một thiết kế có thể tham số hóa nhóm máy đích:

```yaml
---
- name: Quan sat nhom may duoc yeu cau
  hosts: "{{ target_group | default('lab') }}"
  gather_facts: false

  tasks:
    - name: Hien thi host va moi truong dang kiem tra
      ansible.builtin.debug:
        msg: "Host={{ inventory_hostname }}, env={{ deploy_env | default('dev') }}"
```

Giả sử lưu thành `select-target.yml`, xem trước danh sách host:

```bash
ansible-playbook -i inventory.ini select-target.yml \
  -e '{"target_group":"lab","deploy_env":"staging"}' \
  --list-hosts
```

Với inventory minh họa, Ansible chọn `lab01` và `lab02`. Bạn có thể giới hạn thêm:

```bash
ansible-playbook -i inventory.ini select-target.yml \
  -e '{"target_group":"lab","deploy_env":"staging"}' \
  --limit lab01 \
  --list-hosts
```

Lúc này tập host hiệu lực chỉ còn `lab01`. **`--limit` giới hạn tập máy được chọn; nó không đổi giá trị `target_group` hay `deploy_env`.**

Thực hành vận hành tốt là **không mở tùy ý giá trị `target_group` cho người dùng không được phép triển khai production**. Có thể cố định `hosts` cho từng playbook hoặc xác thực tham số từ hệ thống kiểm soát truy cập/pipeline; kiểm tra `--list-hosts` và dùng `--limit` trước khi chạy thật.

Lưu ý: `--extra-vars` cũng có thể đặt những biến Ansible dùng để điều khiển kết nối, chẳng hạn `ansible_user` hoặc `ansible_become`. Đừng dùng cách này để vô tình ghi đè quy tắc SSH/sudo đã được quản lý bằng inventory.

## 10. Bí mật: không để token và mật khẩu trên dòng lệnh

Đừng truyền thông tin nhạy cảm trực tiếp như sau:

```bash
# KHONG SU DUNG: ví dụ về kiểu truyền dễ lộ bí mật
ansible-playbook site.yml -e 'api_token=SECRET_VALUE'
```

Dù shell có thể ẩn một số dữ liệu khỏi màn hình, nội dung dòng lệnh vẫn có thể xuất hiện trong lịch sử shell, danh sách tiến trình, log CI/CD hoặc log của công cụ chạy job. Quoting chỉ giải quyết cú pháp shell; nó **không mã hóa** giá trị.

### Dùng tệp biến được bảo vệ bằng Ansible Vault

Tạo tệp Vault bằng trình soạn thảo được Ansible hỗ trợ:

```bash
ansible-vault create vars/secrets.yml
```

Trong phiên soạn thảo được bảo vệ, nhập YAML như ví dụ minh họa:

```yaml
api_token: "thay-bang-gia-tri-bi-mat-that"
```

Sau khi lưu, tệp `vars/secrets.yml` được mã hóa và nội dung không còn là YAML dạng rõ trên đĩa. Không dùng lại chuỗi minh họa ở trên làm token thật. Đưa mật khẩu/khóa giải mã Vault vào một kênh bí mật được bảo vệ.

Một playbook có thể nhận cả biến thông thường lẫn biến Vault:

```bash
ansible-playbook -i inventory.ini site.yml \
  -e @vars/staging.yml \
  -e @vars/secrets.yml \
  --ask-vault-pass
```

`--ask-vault-pass` hỏi mật khẩu **giải mã Vault**; nó khác `--ask-become-pass` dùng cho nâng quyền sudo. Việc Vault giải mã được bí mật chỉ bảo vệ giai đoạn lưu trữ; khi chạy, vẫn cần tránh ghi giá trị vào output, debug, diff hoặc log.

Khi playbook sử dụng biến nhạy cảm, có thể đánh dấu task phù hợp:

```yaml
- name: Su dung tham so bi mat trong module duoc phep
  ansible.builtin.debug:
    msg: "Task minh hoa - khong in api_token"
  no_log: true
```

`no_log: true` chỉ giúp hạn chế hiển thị kết quả **của task đó**; không làm an toàn tất cả các task khác hoặc các công cụ ngoài Ansible. Ví dụ trên chỉ minh họa vị trí cấu hình. Trong dự án thực, thêm `no_log` trực tiếp vào task thực sự dùng `api_token` và tránh in bí mật bằng `debug`.

Ngoài Vault, môi trường tự động có thể kết nối hệ quản lý bí mật được cho phép. Dù theo cách nào, chỉ người và job cần thiết mới được quyền lấy bí mật, và không đưa password Vault cùng file mã hóa lên chung nguồn không kiểm soát.

## 11. Kiểm tra cú pháp, giá trị và ảnh hưởng trước khi triển khai

Vì extra vars chỉ được cung cấp khi gọi Ansible, việc kiểm thử nên dùng **cùng bộ biến và inventory** với lượt chạy thực tế.

### Kiểm tra cú pháp playbook

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e @vars/staging.yml \
  --syntax-check
```

`--syntax-check` phát hiện một số lỗi cú pháp/cấu trúc playbook, nhưng **không chạy task `assert`**, không xác nhận host kết nối được và không bảo đảm mọi biểu thức chỉ được giải quyết lúc chạy đều hợp lệ.

### Xem trước host sẽ bị tác động

```bash
ansible-playbook -i inventory.ini select-target.yml \
  -e '{"target_group":"lab","deploy_env":"staging"}' \
  --list-hosts
```

`--list-hosts` đọc host pattern được xác định từ biến để hiện tập máy đích. Đây là bước cần thiết với playbook chọn máy bằng `target_group` hoặc biến khác.

### Chạy bước xác thực đầu vào

```bash
ansible-playbook -i inventory.ini inspect-vars.yml \
  -e @vars/staging.yml \
  --limit lab01
```

Ví dụ này chỉ chạy `assert` và `debug` trên host `lab01`, không thực hiện tác vụ cấu hình. Khi chuyển sang playbook thật, nên tổ chức bước xác thực trước các task thay đổi trạng thái.

### Kiểm tra trước khi thay đổi cấu hình

```bash
ansible-playbook -i inventory.ini site.yml \
  -e @vars/staging.yml \
  --limit lab01 \
  --check --diff
```

`--check` yêu cầu mô phỏng thay đổi đối với các module hỗ trợ check mode; `--diff` hiển thị thay đổi được hỗ trợ, có thể chứa nội dung nhạy cảm. Một số module bị bỏ qua trong check mode hoặc có hành vi riêng. **Check mode không thay thế việc review playbook, kiểm soát người dùng/quyền truy cập và kiểm thử trên môi trường thử nghiệm.**

Đặc biệt, nếu `-e` ghi đè `ansible_connection`, `ansible_become` hoặc giá trị điều kiện trong task, hành vi của cùng playbook có thể khác xa so với chạy bằng mặc định. Vì thế hãy lưu lại tập tham số không nhạy cảm của từng lượt chạy và kiểm soát nguồn bí mật riêng.

## 12. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `'release_version' is undefined` | Thiếu biến bắt buộc, gõ sai tên hoặc chưa nạp tệp | Kiểm tra `-e`, tên khóa trong tệp và `is defined` |
| `replicas` có giá trị "3" nhưng task đòi số nguyên | Dùng `key=value` nên biến là chuỗi | Truyền JSON/YAML hoặc chuyển kiểu có chủ đích |
| `when: feature_enabled` chạy dù truyền `enabled=false` | Chuỗi `"false"` truthy, hoặc dùng sai tên biến | Dùng boolean thật trong JSON/YAML và kiểm tra đúng biến |
| JSON truyền từ terminal bị lỗi parse | Shell làm mất hoặc đổi dấu nháy | Dùng `-e @file.json` hoặc escape đúng theo shell |
| `-e @vars/staging.yml` báo không tìm thấy tệp | Sai đường dẫn hoặc thư mục làm việc | Dùng đường dẫn tuyệt đối hoặc chạy từ đúng thư mục dự án |
| Biến trong play `vars` bị giá trị khác đè | Extra vars có ưu tiên cao | Kiểm tra toàn bộ `-e` và lựa chọn tên biến |
| Biến dictionary bị mất khóa con | Hai nguồn đặt lại cùng biến dictionary | Kiểm tra cách hợp nhất, xác định nguồn sở hữu giá trị |
| Không thấy host nào được chọn | `target_group` hoặc pattern không khớp inventory | Chạy `--list-hosts`, kiểm tra tên group và `--limit` |
| Kiểm tra cú pháp đạt nhưng khi chạy `assert` lỗi | `--syntax-check` không thực thi task kiểm tra | Chạy playbook xác thực thật với bộ biến cuối cùng |
| Lộ token trong output hoặc log | Truyền trực tiếp secret qua `-e` hoặc in `debug` | Dùng Vault/secret manager, tránh log bí mật, áp dụng `no_log` cho task phù hợp |
| `-e 'ansible_become=false'` gây lỗi quyền | Ghi đè biến kết nối/nâng quyền | Không cho đầu vào tùy ý thay các biến `ansible_*`, kiểm tra quyền đúng ngữ cảnh |

### Cách chẩn đoán có hệ thống

Khi một tham số không cho kết quả mong muốn, kiểm tra theo thứ tự:

1. **Tên biến:** đã gõ đúng và playbook thực sự tham chiếu tới biến đó chưa?
2. **Định dạng:** đang dùng `key=value`, JSON hay `@file`; kiểu dữ liệu thực tế là gì?
3. **Thứ tự nguồn:** có lặp nhiều `-e` hoặc định nghĩa trong play/inventory/role không?
4. **Phạm vi áp dụng:** biến đó dùng cho task nào, host/group nào, biểu thức Jinja2 nào?
5. **Xác thực:** điều kiện `assert` có phản ánh yêu cầu của ứng dụng không?
6. **Tác động thực tế:** đã xem `--list-hosts` và kiểm tra thay đổi trên một host thử nghiệm chưa?

Dùng `ansible.builtin.debug` và `type_debug` cho những biến **không nhạy cảm** khi cần xác định giá trị/kiểu trong ngữ cảnh playbook. Hạn chế bật log quá chi tiết hoặc dump toàn bộ biến vì có thể lộ bí mật.

## 13. Bài thực hành tổng hợp

**Tình huống:** Đội vận hành quản lý ứng dụng `orders` trên nhóm `lab` và cần kiểm tra bộ tham số để sau này triển khai bằng playbook có roles. Mặc định là môi trường `dev`, nhưng một lần chạy thử cần `staging` với phiên bản `1.4.2` và ba replica.

Thực hiện trên các tệp `inventory.ini` và `inspect-vars.yml` ở mục 2:

1. Chạy với mặc định, ghi nhận `app_name`, `deploy_env`, `release_version` và kiểu của `replicas`.
2. Chạy bằng `-e 'app_name=orders deploy_env=staging release_version=1.4.2 replicas=3'` và quan sát kiểu của `replicas`.
3. Chạy lại bằng đối tượng JSON với `"replicas":3`, so sánh output `type_debug`.
4. Tạo `vars/staging.yml` như mục 5, chạy `-e @vars/staging.yml` và xác nhận kết quả.
5. Ghi đè `release_version` bằng `-e 'release_version=1.4.3'` đặt sau `-e @vars/staging.yml`; xác định nguồn có hiệu lực.
6. Thử `-e '{"replicas":0}'` và `-e '{"deploy_env":"unknown"}'` để quan sát `assert` chặn giá trị không hợp lệ.
7. Chạy `--syntax-check` và `--list-hosts` với cùng tập tham số dự kiến.
8. Giải thích vì sao mật khẩu/secret cần được truyền theo kênh Vault hoặc secret manager, thay vì chèn trực tiếp trong `key=value`.

Ghi nhận kết quả dự kiến:

| Cách truyền | `deploy_env` | `replicas` | Kiểu `replicas` | Hợp lệ với playbook mẫu? |
| --- | --- | --- | --- | --- |
| Không truyền `-e` | `dev` | `1` | Integer | Có |
| `-e '... replicas=3'` | `staging` | `"3"` | String | Có, nhờ kiểm tra chuyển kiểu |
| `-e '{"replicas":3,...}'` | `staging` | `3` | Integer | Có |
| `-e @vars/staging.yml` | `staging` | `3` | Integer | Có |
| `-e '{"replicas":0}'` | `dev` mặc định | `0` | Integer | Không, `replicas >= 1` |
| `-e '{"deploy_env":"unknown"}'` | `unknown` | `1` mặc định | Integer | Không, ngoài tập môi trường cho phép |

**Tiêu chí hoàn thành:** Bạn chọn được định dạng truyền biến phù hợp với dữ liệu, dự đoán đúng giá trị có hiệu lực khi các nguồn xung đột, xác thực giá trị trước khi cấu hình máy và giữ dữ liệu nhạy cảm ngoài dòng lệnh và log.

## Câu hỏi tự kiểm tra

1. `--extra-vars` khác việc chỉnh sửa biến trong `group_vars` ở điểm nào?
2. Vì sao `-e 'replicas=3'` và `-e '{"replicas":3}'` không tương đương hoàn toàn?
3. Dấu `@` trong `-e @vars/staging.yml` có ý nghĩa gì?
4. Nếu một biến cùng tên được khai báo trong `vars` của play và trong `-e`, nguồn nào ưu tiên?
5. Vì sao `-e 'feature_enabled=false'` có thể khiến điều kiện boolean chạy sai?
6. Chạy `--syntax-check` thành công có bảo đảm giá trị đầu vào hợp lệ không? Vì sao?
7. Bạn nên làm gì trước khi một biến từ `-e` quyết định nhóm host production cần triển khai?
8. Vì sao không nên đặt token ngay trong chuỗi `--extra-vars`, kể cả khi dùng dấu nháy?
9. Khi kết hợp hai `-e` có khóa trùng nhau, bạn kiểm tra thứ tự và kiểu dữ liệu thế nào?
10. Tại sao truyền được biến không có nghĩa playbook tự làm điều gì đó với biến ấy?

## Tài liệu tham khảo

- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Ansible precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — ansible-playbook CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
- [Ansible — Jinja2 filters and data types](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_filters.html)
- [Ansible — Using encrypted variables and files](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_using_encrypted_content.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)

