# Tạo custom facts và quản lý thư mục facts cục bộ

Ansible có thể tự thu thập thông tin từ máy được quản lý, như hệ điều hành, địa chỉ mạng, bộ nhớ và hostname. Những thông tin này được gọi là **facts**. Tuy nhiên, trong vận hành thực tế, bạn còn cần những dữ liệu riêng mà Ansible không biết sẵn: phiên bản ứng dụng đã triển khai, môi trường vận hành, tên nhóm chịu trách nhiệm hoặc dấu hiệu một cấu hình đã tồn tại.

**Custom facts dạng local facts** cho phép đặt những dữ liệu đó vào các tệp có đuôi `.fact` trên **máy được quản lý**. Khi thu thập facts, Ansible đọc chúng và đưa kết quả vào namespace `ansible_facts['ansible_local']`.

Bài này thuộc chương **Facts** của module học tự động hóa cấu hình hạ tầng bằng Ansible. Bạn sẽ tạo và quản lý thư mục facts, viết dữ liệu bằng JSON/INI hoặc chương trình thực thi, nạp lại facts trong cùng playbook, kiểm tra dữ liệu bằng Jinja2 và hiểu tác động tới inventory, roles, Vault cũng như vận hành nhiều máy nhất quán.

**Kết quả học tập:** Sau bài, bạn có thể xác định đúng nơi đặt `.fact`, kiểm soát quyền của tệp, truy xuất `ansible_local`, tự làm một lab trên `localhost`, và xử lý các lỗi phổ biến khi facts không xuất hiện hoặc bị cũ.

## 1. Phân biệt custom facts với các nguồn biến khác

Ansible có nhiều cách đưa dữ liệu vào playbook. Ba khái niệm thường bị gọi chung là "facts", nhưng có vòng đời khác nhau:

| Cơ chế | Nguồn dữ liệu | Nơi tồn tại | Cách đọc/ghi thường gặp |
| --- | --- | --- | --- |
| **Facts được thu thập** | Thông tin mà module `ansible.builtin.setup` lấy từ hệ thống | Biến `ansible_facts` của host trong lần chạy; có thể có fact cache | `gather_facts: true`, `ansible.builtin.setup` |
| **Custom local facts** | File `*.fact` do người quản trị đặt trên máy đích | Nội dung file tồn tại trên máy đích; giá trị được đưa vào `ansible_local` khi thu thập | Tạo file rồi gọi `setup`, truy cập `ansible_facts['ansible_local']` |
| **Facts tạo bằng `set_fact`** | Biểu thức, biến và kết quả task tại runtime | Host variable trong lần chạy hiện tại; có thể cache theo cơ chế riêng | `ansible.builtin.set_fact` |
| **Inventory variables** | `group_vars`, `host_vars`, inventory plugin | Dữ liệu cấu hình của dự án hoặc hệ thống inventory | `hostvars`, biến trực tiếp trong task |

Custom local facts phù hợp với **metadata của máy** được một quy trình quản trị cung cấp, chẳng hạn:

- Máy thuộc nhóm ứng dụng nào, nhãn môi trường nào?
- Một thành phần đã được đăng ký/khởi tạo theo chính sách nào?
- Phiên bản cấu hình được đóng gói là bao nhiêu?
- Một file cấu hình được kiểm tra là đang tồn tại hay không?

Dữ liệu từ local facts chỉ là **điều mà file trên máy đích khai báo hoặc chương trình sinh ra**. Ansible không xác thực thay bạn tính chính xác về mặt nghiệp vụ của dữ liệu này. Chẳng hạn, một tệp `app.fact` ghi phiên bản `2.0` không chứng minh ứng dụng đang chạy đúng phiên bản `2.0` nếu không có bước kiểm chứng tương ứng.

> **Điểm cần nhớ:** "Local" trong *local facts* nghĩa là dữ liệu nằm cục bộ trên **managed node**. Nó không có nghĩa Ansible tự đọc thư mục `facts.d` trên control node khi đang quản lý máy từ xa.

## 2. Cấu trúc thư mục facts và quy tắc đặt tên

Trên hệ Linux/Unix được quản lý theo cơ chế thông thường, module `ansible.builtin.setup` tìm custom local facts trong thư mục mặc định:

```text
/etc/ansible/facts.d/
```

Ví dụ:

```text
Managed node: web01
└── /etc/
    └── ansible/
        └── facts.d/
            ├── app.fact          # JSON tĩnh
            ├── deployment.fact   # INI tĩnh
            └── runtime.fact      # script thực thi, xuất JSON
```

Các nguyên tắc quan trọng:

1. **Tên file cần có đuôi `.fact`** để được xử lý như local facts. File `app.json` hoặc `deployment.ini` đặt cùng thư mục không tự động trở thành local fact.
2. Với **file không thực thi**, nội dung có thể là JSON hoặc INI hợp lệ.
3. Với **file có quyền thực thi**, Ansible thực thi tệp và mong nội dung **stdout là JSON hợp lệ**.
4. Phần tên file trước `.fact` trở thành khóa dưới `ansible_local`, ví dụ `app.fact` → `ansible_local['app']`.
5. Khi có nhiều host, **mỗi host có thư mục và dữ liệu riêng**. Một tệp trên `web01` không tự xuất hiện trên `web02`.
6. Đường dẫn facts tùy chỉnh có thể được truyền bằng tham số **`fact_path`** của module `ansible.builtin.setup`. Đây là cách thuận tiện để học trên môi trường lab mà không cần ghi vào `/etc`.

Để xem một thư mục đã được tạo trên máy Linux, dùng các lệnh chỉ đọc:

```bash
ls -ld /etc/ansible/facts.d
ls -la /etc/ansible/facts.d
```

Nếu thư mục chưa tồn tại, đó không nhất thiết là lỗi Ansible. Hệ thống có thể chưa từng triển khai custom local facts. Với môi trường thật, nên để playbook hoặc role đảm bảo thư mục tồn tại và thuộc sở hữu phù hợp.

### 2.1. Phân biệt thư mục facts với thư mục biến của dự án

| Đường dẫn | Thường nằm ở đâu? | Đối tượng sử dụng |
| --- | --- | --- |
| `inventories/prod/group_vars/` | Repository/control node | Ansible nạp biến theo group inventory |
| `inventories/prod/host_vars/` | Repository/control node | Ansible nạp biến theo tên host inventory |
| `roles/web/vars/` | Repository/control node | Biến được quản lý theo ngữ cảnh role |
| `/etc/ansible/facts.d/` | **Máy Linux được quản lý** | `setup` đọc local facts từ host đó |
| `/tmp/ansible-facts-lab/` | Máy mà bạn chọn làm host lab | Thư mục facts tùy chỉnh khi gọi `setup: fact_path: ...` |

`group_vars` và `host_vars` thể hiện chính sách cấu hình được điều khiển từ dự án. Local facts thể hiện metadata có mặt trên hệ thống đích. Bạn có thể kết hợp chúng trong cùng template Jinja2, nhưng cần hiểu dữ liệu nào là nguồn đáng tin cho quyết định đang triển khai.

## 3. Tạo custom fact tĩnh bằng JSON

JSON là lựa chọn dễ hiểu khi muốn lưu các trường có kiểu dữ liệu rõ ràng: chuỗi, số, boolean, danh sách và object lồng nhau.

Giả sử trên một máy Linux có file `/etc/ansible/facts.d/app.fact` với nội dung:

```json
{
  "application": {
    "name": "demo-api",
    "port": 8080,
    "enabled": true
  },
  "metadata": {
    "environment": "lab",
    "owner_team": "platform"
  }
}
```

Khi Ansible đọc được file này qua module `setup`, phần tương ứng trong kết quả sẽ có cấu trúc khái niệm:

```yaml
ansible_facts:
  ansible_local:
    app:
      application:
        name: demo-api
        port: 8080
        enabled: true
      metadata:
        environment: lab
        owner_team: platform
```

Dưới dạng Jinja2, bạn có thể đọc:

```yaml
- name: In ten ung dung tu custom fact
  ansible.builtin.debug:
    msg: >-
      {{ ansible_facts['ansible_local']['app']['application']['name'] }}
      dang duoc khai bao tai cong
      {{ ansible_facts['ansible_local']['app']['application']['port'] }}
```

Phân tách đường dẫn truy cập:

```text
ansible_facts
  └── ansible_local
       └── app                   <- ten file app.fact
            ├── application
            │    ├── name
            │    ├── port
            │    └── enabled
            └── metadata
                 ├── environment
                 └── owner_team
```

Số `8080` trong JSON là **number** và `true` là **boolean**. Nếu file chứa `"8080"` hoặc `"true"`, đó lại là chuỗi. Khi dùng trong điều kiện hoặc tính toán, phải để ý kiểu dữ liệu.

### 3.1. Tạo tệp bằng module Ansible

Trên một host Linux được phép quản lý, quy trình thường là tạo thư mục rồi sao chép file `.fact` tới đúng vị trí:

```yaml
- name: Dam bao thu muc facts ton tai
  ansible.builtin.file:
    path: /etc/ansible/facts.d
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Cai dat local fact app
  ansible.builtin.copy:
    src: files/app.fact
    dest: /etc/ansible/facts.d/app.fact
    owner: root
    group: root
    mode: "0644"
```

Hai task này cần quyền phù hợp, thường được chạy dưới play có `become: true` trên Linux. Trong task `copy`, `src: files/app.fact` là tệp nguồn từ control node/repository theo cơ chế tìm file của Ansible; `dest` là tệp được tạo trên máy đích.

Chú ý đặt `mode: "0644"` cho fact tĩnh vì nó **không cần quyền thực thi**. Không gán `0755` cho mọi file `.fact` một cách máy móc: việc tạo quyền thực thi sẽ làm Ansible cố chạy file như chương trình.

### 3.2. Khi nào JSON phù hợp?

JSON thuận tiện cho metadata có cấu trúc lồng nhau. Với fact tĩnh, nó cũng giúp công cụ quản trị kiểm tra định dạng trước khi triển khai. Không thêm comment kiểu `# ...` hay dấu phẩy thừa vì JSON thuần không hỗ trợ chúng.

File `.fact` dạng JSON không cần chứa khóa `ansible_local` ở cấp cao nhất; module `setup` tự đặt dữ liệu dưới `ansible_local[<ten-file>]`.

## 4. Tạo custom fact tĩnh bằng INI

INI là định dạng dạng section và cặp `key=value`, thích hợp cho metadata phẳng.

Ví dụ `/etc/ansible/facts.d/deployment.fact`:

```ini
[general]
release = 2026.12
environment = lab
owner = platform

[features]
metrics_enabled = yes
worker_count = 3
```

Kết quả sẽ được nhóm theo tên file và section:

```yaml
ansible_local:
  deployment:
    general:
      release: "2026.12"
      environment: lab
      owner: platform
    features:
      metrics_enabled: "yes"
      worker_count: "3"
```

Khác với JSON, trình đọc INI thường trả **chuỗi** cho các giá trị, kể cả `3` và `yes`. Vì thế, khi cần làm phép tính hoặc kiểm tra boolean, chuyển kiểu một cách có chủ đích:

```yaml
- name: Xu ly fact INI theo kieu du lieu mong muon
  ansible.builtin.debug:
    msg:
      workers: "{{ ansible_facts['ansible_local']['deployment']['features']['worker_count'] | int }}"
      metrics_enabled: "{{ ansible_facts['ansible_local']['deployment']['features']['metrics_enabled'] | bool }}"
```

Trong INI, tên **option/key** thường được trình đọc chuẩn hóa thành chữ thường. Ví dụ nếu khai báo `OwnerTeam = Platform`, bạn không nên kỳ vọng có thể truy cập bằng `OwnerTeam`; hãy dùng tên khóa chữ thường, nhất quán ngay từ đầu.

**Nên chọn:** JSON khi có object/list, số và boolean rõ kiểu; INI khi cần quản lý thông tin đơn giản theo section và chấp nhận việc ép kiểu ở task sử dụng.

## 5. Tạo custom fact động bằng script thực thi

Đôi khi bạn muốn local fact phản ánh một trạng thái được kiểm tra trên máy đích, chẳng hạn file cấu hình của ứng dụng có tồn tại hay không. Khi đó `.fact` có thể là một chương trình thực thi.

Ví dụ file `/etc/ansible/facts.d/runtime.fact` dùng Python 3:

```python
#!/usr/bin/env python3
import json
from pathlib import Path

config_file = Path("/etc/demo-api/config.yml")

result = {
    "application": {
        "config_present": config_file.is_file(),
        "config_path": str(config_file),
    }
}

print(json.dumps(result))
```

Yêu cầu để Ansible xử lý tệp này theo dạng executable fact:

- Tên file kết thúc bằng **`.fact`**.
- Có **shebang** trỏ đến interpreter có sẵn và phù hợp.
- Tệp có quyền thực thi, ví dụ `mode: "0755"`, với owner/group được quản lý chặt chẽ.
- Chương trình chạy thành công trong ngữ cảnh người dùng mà module `setup` sử dụng.
- **Stdout chỉ chứa JSON hợp lệ**. Các log chẩn đoán, banner hay thông báo tùy ý trên stdout có thể làm phân tích JSON thất bại.

Nếu script cần báo lỗi chẩn đoán, hãy dùng stderr theo nguyên tắc an toàn và trả mã thoát phù hợp; tránh in thông tin nhạy cảm. Script fact nên chạy nhanh, có thể lặp lại và không gây thay đổi trạng thái.

Khi `runtime.fact` trả JSON đúng cấu trúc, playbook có thể đọc:

```yaml
- name: Hien thi fact kiem tra file
  ansible.builtin.debug:
    msg:
      config_present: >-
        {{ ansible_facts['ansible_local']['runtime']['application']['config_present'] }}
      config_path: >-
        {{ ansible_facts['ansible_local']['runtime']['application']['config_path'] }}
```

Giá trị `config_present` được tính **khi script được thực thi trong quá trình thu thập facts**. Nó có thể thay đổi ở lần thu thập sau nếu file kiểm tra xuất hiện hoặc biến mất.

### 5.1. Khác biệt giữa file tĩnh và script

| Tiêu chí | JSON/INI tĩnh | Script `.fact` thực thi |
| --- | --- | --- |
| Quyền tệp gợi ý | `0644` nếu không chứa dữ liệu nhạy cảm | `0755` nếu cần thực thi |
| Khi nào có dữ liệu mới? | Khi nội dung file được cập nhật và facts được nạp lại | Mỗi lần script được chạy khi thu thập facts |
| Kiểu dữ liệu đầu ra | JSON hoặc INI | **JSON hợp lệ trên stdout** |
| Phụ thuộc | Bộ phân tích facts | Interpreter, package và quyền mà script yêu cầu |
| Rủi ro | Metadata cũ, thông tin nhạy cảm trong file | Thực thi mã trên host, thời gian chạy và phụ thuộc hệ thống |

Vì script fact **thực sự được thực thi**, chỉ triển khai mã đã review từ nguồn tin cậy. Nếu `setup` chạy với `become: true`, script có thể được thực thi với quyền nâng cao tương ứng; quyền sở hữu và cập nhật file phải được kiểm soát nghiêm ngặt.

## 6. Thu thập và đọc local facts bằng setup

### 6.1. Thu thập facts mặc định trước tasks

Play có:

```yaml
---
- name: Doc thong tin may Linux
  hosts: web
  gather_facts: true

  tasks:
    - name: In local fact neu da co
      ansible.builtin.debug:
        msg: >-
          {{ ansible_facts.get('ansible_local', {}).get('app', {}) }}
```

Khi `gather_facts: true`, Ansible thực hiện bước thu thập facts trước khi chạy danh sách task. Với môi trường Linux thông thường và thư mục mặc định, các local facts đang có trong `/etc/ansible/facts.d` được nạp vào `ansible_facts['ansible_local']`.

Nếu chưa có `app.fact`, truy cập thẳng `ansible_facts['ansible_local']['app']` có thể gây lỗi undefined. Cách `get(..., {})` ở trên chỉ dùng để **quan sát**; với dữ liệu bắt buộc, nên dùng `assert` để báo rõ thiếu fact.

### 6.2. Thu thập có chủ đích sau khi tạo file

Đây là một tình huống dễ gây nhầm:

```text
Bắt đầu play: gather_facts=true
           |
           v
Ansible đọc những file .fact đang có
           |
           v
Task copy tạo /etc/ansible/facts.d/app.fact mới
           |
           v
ansible_facts['ansible_local'] CHƯA tự cập nhật
           |
           v
Gọi setup thêm lần nữa để đọc file mới
           |
           v
Task tiếp theo mới dùng fact vừa tạo
```

Để nạp lại:

```yaml
- name: Nap lai local facts sau khi copy file
  ansible.builtin.setup:
    filter:
      - ansible_local
```

Nếu bạn đã dùng một đường dẫn facts khác, truyền thêm `fact_path`:

```yaml
- name: Doc facts tu thu muc lab
  ansible.builtin.setup:
    fact_path: /tmp/ansible-facts-lab
    filter:
      - ansible_local
```

Tham số `filter` yêu cầu module chỉ trả các khóa matching bộ lọc, giúp đầu ra gọn hơn. `fact_path` cho biết nơi tìm file `.fact` **trên host được quản lý**. Nếu `gather_facts: false`, bạn vẫn có thể gọi `setup` tường minh khi đến bước cần local facts.

### 6.3. Kiểm tra bằng lệnh ad hoc

Với inventory có host `web01`, đọc local facts từ thư mục mặc định:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.setup \
  -a '{"filter": ["ansible_local"]}'
```

Nếu dùng thư mục tùy chỉnh:

```bash
ansible -i inventory.ini web01 \
  -m ansible.builtin.setup \
  -a '{"fact_path": "/tmp/ansible-facts-lab", "filter": ["ansible_local"]}'
```

Đây là cú pháp Bash. Khi dùng PowerShell, cách quote JSON của shell có thể cần điều chỉnh. Kết quả phải được đọc **theo từng host**: một host có `app.fact` không đồng nghĩa các host khác đã có file tương ứng.

Lưu ý: bộ lọc chỉ ảnh hưởng nội dung facts được trả về, không phải công cụ bảo mật. Không coi output `setup` an toàn để chia sẻ nếu custom facts chứa dữ liệu nội bộ.

## 7. Thực hành hoàn chỉnh: quản lý facts trong thư mục lab

Bài lab này được thiết kế để chạy qua **`localhost` với kết nối local**, không cần máy ảo bên ngoài và không ghi vào thư mục hệ thống `/etc`. Bạn sẽ tự tạo tệp JSON `.fact`, nạp lại bằng `setup`, kiểm tra kết quả và chạy lại để quan sát tính idempotent của các task quản lý file.

### 7.1. Cấu trúc dự án

```text
ansible-local-facts-lab/
├── inventory.ini
└── site.yml
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

Máy chạy Ansible cần có `ansible-core` và Python phù hợp cho module `file`, `copy` và `setup`.

### 7.2. Viết playbook site.yml

```yaml
---
- name: Tao va thu thap custom local fact trong lab
  hosts: lab
  gather_facts: false

  vars:
    lab_fact_path: /tmp/ansible-facts-lab

  tasks:
    - name: Dam bao thu muc lab facts ton tai
      ansible.builtin.file:
        path: "{{ lab_fact_path }}"
        state: directory
        mode: "0755"

    - name: Tao file JSON app.fact khong thuc thi
      ansible.builtin.copy:
        dest: "{{ lab_fact_path }}/app.fact"
        mode: "0644"
        content: |
          {
            "application": {
              "name": "demo-api",
              "port": 8080,
              "enabled": true
            },
            "metadata": {
              "environment": "lab",
              "owner_team": "platform"
            }
          }

    - name: Nap local facts tu thu muc vua tao
      ansible.builtin.setup:
        fact_path: "{{ lab_fact_path }}"
        filter:
          - ansible_local

    - name: Xac minh app fact da duoc nap
      ansible.builtin.assert:
        that:
          - "'app' in ansible_facts['ansible_local']"
          - "ansible_facts['ansible_local']['app']['application']['name'] == 'demo-api'"
          - "(ansible_facts['ansible_local']['app']['application']['port'] | int) == 8080"
          - "ansible_facts['ansible_local']['app']['application']['enabled'] | bool"
        fail_msg: "Local fact app chua duoc nap hoac co gia tri khong hop le"

    - name: In gia tri khong nhay cam de doi chieu
      ansible.builtin.debug:
        msg:
          inventory_host: "{{ inventory_hostname }}"
          app_name: "{{ ansible_facts['ansible_local']['app']['application']['name'] }}"
          port: "{{ ansible_facts['ansible_local']['app']['application']['port'] }}"
          environment: "{{ ansible_facts['ansible_local']['app']['metadata']['environment'] }}"
```

Cách đọc playbook:

1. `gather_facts: false` bỏ qua lần thu thập tự động ban đầu, vì thư mục facts của lab **chưa được tạo** khi play bắt đầu.
2. `ansible.builtin.file` đảm bảo thư mục `/tmp/ansible-facts-lab` tồn tại.
3. `ansible.builtin.copy` tạo file `app.fact` dạng JSON, **không có quyền thực thi**.
4. `ansible.builtin.setup` đọc dữ liệu từ `fact_path` tùy chỉnh.
5. `ansible.builtin.assert` xác minh tên fact, kiểu dữ liệu và nội dung mong đợi.
6. `ansible.builtin.debug` in một số trường không nhạy cảm để dễ kiểm tra.

Với `ansible_connection=local`, control node và managed node của lab là cùng một máy về mặt vật lý; đây chỉ là lựa chọn thực hành. Nếu chạy inventory SSH tới máy khác, thư mục và file `.fact` sẽ được tạo trên **máy đó**.

### 7.3. Chạy và đối chiếu kết quả

Từ thư mục `ansible-local-facts-lab/`:

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml
```

Khi mọi bước thành công, bạn sẽ thấy task `assert` báo **ok** và phần `debug` có giá trị tương ứng:

```yaml
msg:
  inventory_host: localhost
  app_name: demo-api
  port: 8080
  environment: lab
```

Đây là **minh họa các giá trị**; cấu trúc hiển thị có thể khác theo callback và phiên bản Ansible. Play recap thường có `failed=0`, `unreachable=0` sau khi chạy thành công.

Chạy lần thứ hai:

```bash
ansible-playbook -i inventory.ini site.yml
```

Vì thư mục và nội dung `app.fact` đã đúng, các task `file` và `copy` thường chuyển sang **`changed: false`**, minh họa việc quản lý trạng thái nhất quán. `setup`, `assert` và `debug` không chủ đích thay đổi cấu hình.

Có thể kiểm tra trực tiếp fact đã viết trên máy lab:

```bash
ls -l /tmp/ansible-facts-lab/app.fact
cat /tmp/ansible-facts-lab/app.fact
```

Thử gọi setup ad hoc để xem namespace:

```bash
ansible -i inventory.ini lab \
  -m ansible.builtin.setup \
  -a '{"fact_path": "/tmp/ansible-facts-lab", "filter": ["ansible_local"]}'
```

**Giới hạn của check mode trong lab:** Lần đầu chạy với `--check`, task `file` và `copy` có thể chỉ mô phỏng việc tạo thư mục/file, nên `setup` phía sau chưa đọc được fact như dự kiến. Hãy chạy lab thật trên `localhost` trước, sau đó mới thử `--check --diff` để quan sát thay đổi dự kiến. `--diff` có thể hiển thị nội dung file; không dùng nó với secret.

### 7.4. Thay đổi fact rồi thu thập lại

Trong bản lab, sửa trường `"port": 8080` thành `"port": 9090` trong **nội dung của task `copy`**, đồng thời sửa điều kiện `assert` mong đợi sang `9090`. Chạy lại playbook để file trên host được cập nhật, rồi `setup` đọc giá trị mới.

Điều quan trọng là phải giữ cả hai bước: **cập nhật file `.fact`** và **thu thập lại facts**. Thay đổi nội dung trên đĩa không tự cập nhật những giá trị đã nạp trong bộ nhớ của playbook đang chạy.

## 8. Tổ chức custom facts cho nhiều host và roles

Khi chuyển từ lab sang nhiều host Linux, hãy quản lý file `.fact` như một tài nguyên cấu hình thông thường bằng Ansible. Một cấu trúc dự án có thể là:

```text
ansible-project/
├── inventories/
│   ├── dev/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all.yml
│   └── prod/
│       ├── hosts.yml
│       └── group_vars/
│           └── all.yml
├── roles/
│   └── local_facts/
│       ├── files/
│       │   └── app.fact
│       └── tasks/
│           └── main.yml
└── site.yml
```

Một role có thể đảm bảo thư mục và file ở đường dẫn mặc định, rồi nạp lại:

```yaml
---
- name: Dam bao thu muc facts Linux
  ansible.builtin.file:
    path: /etc/ansible/facts.d
    state: directory
    owner: root
    group: root
    mode: "0755"
  become: true

- name: Trien khai app.fact da review
  ansible.builtin.copy:
    src: app.fact
    dest: /etc/ansible/facts.d/app.fact
    owner: root
    group: root
    mode: "0644"
  become: true

- name: Thu thap lai local facts
  ansible.builtin.setup:
    filter:
      - ansible_local
  become: true
```

Trong role, `src: app.fact` của module `copy` được tìm theo cơ chế tra cứu file của Ansible, trong đó có thư mục `roles/local_facts/files/`. `become: true` cho phép quản lý `/etc/ansible/facts.d` khi tài khoản SSH có quyền nâng quyền hợp lệ.

Sau khi role chạy, các role hoặc task sau có thể đọc `ansible_facts['ansible_local']['app']` để lấy metadata. Dữ liệu custom fact nên **được thiết kế như một giao diện ổn định**: tên file, khóa, kiểu và ý nghĩa của từng trường cần được thống nhất giữa nơi tạo và nơi dùng.

### 8.1. Kết hợp inventory vars và local facts

Giả sử inventory khai báo:

```yaml
# Vi du mot bien trong group_vars/web.yml
deployment_environment: prod
```

Local fact trên máy lại ghi:

```json
{
  "metadata": {
    "environment": "staging"
  }
}
```

Hai giá trị có thể không khớp. Đừng âm thầm xem chúng là một. Inventory có thể thể hiện **môi trường dự kiến**, còn local fact thể hiện **metadata đang lưu trên host**.

Bạn có thể phát hiện sự khác biệt bằng một task xác nhận:

```yaml
- name: Phat hien metadata khong khop
  ansible.builtin.assert:
    that:
      - ansible_facts['ansible_local']['app']['metadata']['environment'] == deployment_environment
    fail_msg: "Metadata moi truong tren host khong khop inventory"
```

Trong dự án thật, phải xác định ai là **nguồn dữ liệu chuẩn** cho từng thuộc tính. Local facts rất hữu ích để phát hiện drift nhưng không nên được dùng để hợp thức hóa mọi sai khác với cấu hình mong muốn.

### 8.2. Thống nhất định dạng và quyền trên nhiều máy

Nên thống nhất tên file (`app.fact`, `deployment.fact`), cấu trúc JSON/INI, người sở hữu và mode. Với tập máy lớn, lưu source file trong role và dùng `copy`/`template` để triển khai sẽ giúp việc thay đổi được review và tái lập.

Nếu facts phải khác nhau theo môi trường hoặc từng host, dùng `group_vars`, `host_vars` hoặc Jinja2 template làm **đầu vào** để sinh file `.fact`. Kiểm soát việc ghi file bằng cơ chế module idempotent và thu thập lại sau khi thay đổi.

## 9. Quyền truy cập, an toàn và hiệu năng

### 9.1. Quyền thư mục và executable fact

Tệp JSON/INI tĩnh thường chỉ cần quyền đọc cho tài khoản thực thi module `setup`. Quyền `0644` và thư mục `0755` là ví dụ phổ biến với **metadata không nhạy cảm**. Trong môi trường yêu cầu hạn chế người đọc, hãy chọn quyền chặt hơn phù hợp với tài khoản Ansible và chính sách hệ thống.

Executable fact là **mã chạy trên managed node**. Nếu chạy `setup` với quyền root, file `.fact` có thể trở thành đường thực thi mã quyền root. Vì vậy:

- File script cần owner đáng tin, vị trí quản lý tập trung và quyền ghi hạn chế.
- Chỉ triển khai code đã review và kiểm tra đầu ra.
- Không để người dùng ít quyền có thể ghi đè một script được chạy bởi Ansible với quyền cao hơn.
- Tránh script thực thi lệnh thay đổi cấu hình hoặc gọi mạng không cần thiết trong quá trình gather facts.

### 9.2. Custom facts và bí mật

Local facts là dữ liệu được thu thập để playbook sử dụng; output của `setup`, `debug`, fact cache hoặc log có thể hiển thị dữ liệu này. **Không dùng local facts như kho lưu mật khẩu, token hoặc private key.**

Với secrets, cân nhắc Ansible Vault hoặc hệ quản lý bí mật phù hợp; kiểm soát output bằng `no_log` tại những task cần thiết. Vault chủ yếu bảo vệ dữ liệu khi lưu trữ, còn dữ liệu đã giải mã vẫn cần kiểm soát truy cập và log.

### 9.3. Caching và độ mới của facts

Có hai lớp trạng thái khác nhau:

1. **File `.fact` trên host:** tồn tại sau khi playbook kết thúc, cho đến khi được cập nhật/xóa.
2. **Biến `ansible_facts` trong lần chạy Ansible:** phản ánh kết quả thu thập, không tự động theo dõi file liên tục.

Nếu có **fact cache** bền vững, Ansible có thể sử dụng dữ liệu facts đã lưu giữa các lần chạy tùy cấu hình. Điều này giúp giảm chi phí thu thập nhưng làm tăng nguy cơ sử dụng dữ liệu đã cũ khi custom fact hoặc trạng thái máy thay đổi.

Khi một quyết định triển khai phụ thuộc dữ liệu mới nhất, hãy **thu thập lại bằng `ansible.builtin.setup` đúng `fact_path`** và kiểm tra giá trị thực tế. Đừng suy ra file đã thay đổi thì cached fact cũng đổi ngay.

### 9.4. Giữ quá trình thu thập nhẹ

Một script fact chậm có thể làm bước `gather_facts` chậm trên hàng trăm máy. Hãy giảm thao tác tốn thời gian, giới hạn phụ thuộc, xử lý tình huống thiếu file và thiết kế thời gian thực thi hợp lý. Nếu cần dữ liệu từ API hoặc hệ thống quản lý tập trung, không nhất thiết phải ép mọi truy vấn đó vào executable local fact; có thể dùng inventory plugin, lookup/plugin chuyên biệt hoặc task thích hợp.

## 10. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Không có `ansible_local` hoặc thiếu `app` | Chưa chạy `setup`, file không có đuôi `.fact`, sai `fact_path`, hoặc chưa tạo file | Kiểm tra thời điểm gather, `ls` trên host và `setup: fact_path` |
| File ở control node nhưng host không thấy | Đặt local facts sai máy | Dùng `copy`/role để đưa file đến managed node; xác minh ở host đích |
| `app.json` không được nạp | Đuôi file không phải `.fact` | Đổi sang `app.fact` nếu đó là local fact cần thu thập |
| `Failed to parse` / JSON invalid | File JSON sai cú pháp, script in text ngoài JSON | Kiểm tra output thật và cú pháp JSON; stdout chỉ có JSON |
| Script `.fact` không chạy | Thiếu executable bit, sai shebang, thiếu interpreter hoặc quyền | Xem `ls -l`, interpreter, thử chạy script bằng user phù hợp |
| File JSON tĩnh bị cố chạy như script | Gắn quyền thực thi cho file JSON tĩnh | Dùng `mode: "0644"` cho fact tĩnh |
| INI có giá trị `"yes"` nhưng điều kiện sai | Dữ liệu INI là chuỗi, chưa chuyển kiểu | Dùng `| bool`, `| int` theo mục đích; tránh giả định kiểu |
| Giá trị của `ansible_local` chưa đổi sau task `copy` | Facts đã được thu thập trước khi file thay đổi | Chạy `setup` lại sau khi cập nhật file |
| `ansible_local['app']['port']` undefined | JSON có khóa `port` lồng dưới `application` | Kiểm tra cấu trúc thực; dùng đúng `['app']['application']['port']` |
| Chạy được trên một host nhưng host khác thiếu fact | Mỗi host có thư mục riêng, triển khai hoặc quyền khác nhau | Giới hạn kiểm tra từng host; so sánh inventory và file trên máy |
| `--check` báo thiếu fact trong lab mới | Task tạo file chỉ được mô phỏng, `setup` chưa có file thật để đọc | Chạy lab thật trên localhost hoặc chuẩn bị dữ liệu trước |
| Play chậm khi `gather_facts` | Executable fact chậm hoặc phụ thuộc không sẵn | Kiểm tra script và thời gian chạy, giảm tác vụ tốn kém |
| Bị lộ dữ liệu trong `debug` hoặc `setup` | Fact chứa secret hoặc output không được kiểm soát | Không đặt secret trong facts; rà lại nguồn và hệ thống log |

Một cách điều tra có thứ tự là:

```text
Host trong inventory / kết nối
               |
               v
Đường dẫn fact_path trên managed node
               |
               v
Tên file *.fact và quyền tệp
               |
               v
Định dạng JSON/INI hoặc stdout của script
               |
               v
Lần chạy setup/gather_facts gần nhất
               |
               v
Namespace ansible_facts['ansible_local']
               |
               v
Điều kiện/template sử dụng fact
```

Không nên sửa Jinja2 khi chưa xác nhận file fact đã được cài **đúng host**, **đúng path** và **được thu thập lại**. Đồng thời, `SUCCESS` của module `setup` chỉ cho biết module thu thập thành công; bạn vẫn phải xác nhận các khóa nghiệp vụ bắt buộc có giá trị đúng.

## 11. Bài tập tự kiểm tra

Xét một máy Linux có file `/etc/ansible/facts.d/component.fact` không có quyền thực thi, nội dung:

```json
{
  "service": {
    "name": "billing-api",
    "port": 9090,
    "healthy": false
  },
  "owner": {
    "team": "backend"
  }
}
```

Hãy trả lời:

1. Fact sẽ xuất hiện dưới khóa nào trong `ansible_facts['ansible_local']`?
2. Viết biểu thức Jinja2 đọc cổng dịch vụ và tên nhóm quản lý.
3. `healthy` có kiểu dữ liệu nào khi nạp từ JSON?
4. Nếu đổi tên file thành `component.json` mà giữ nguyên nội dung, nó còn được `setup` xử lý như local fact không?
5. Nếu tạo file trong một task sau khi `gather_facts: true` đã chạy, cần làm gì trước khi sử dụng giá trị mới?
6. Một script `runtime.fact` có quyền thực thi nhưng in `Checking...` trước JSON. Điều gì có thể xảy ra?
7. Vì sao cần quản lý quyền ghi đối với script fact nếu playbook dùng `become: true`?
8. Nếu lưu tệp ở `/tmp/custom-facts/component.fact`, cần thêm tham số nào khi gọi `setup`?

**Đáp án có giải thích:**

1. Khóa **`component`**, suy ra từ tên file `component.fact`.
2. Cổng: `ansible_facts['ansible_local']['component']['service']['port']`; nhóm: `ansible_facts['ansible_local']['component']['owner']['team']`.
3. **Boolean**, với giá trị `false`, vì JSON hỗ trợ kiểu boolean.
4. **Không.** Cơ chế local facts dùng các file có hậu tố `.fact`.
5. Gọi lại **`ansible.builtin.setup`** sau khi file đã tồn tại hoặc được cập nhật để nạp giá trị mới.
6. **Có thể lỗi phân tích JSON**, vì stdout không còn là một tài liệu JSON hợp lệ duy nhất.
7. Script có thể được thực thi với quyền nâng cao; quyền ghi lỏng lẻo có thể cho phép người không được phép thay đổi mã được thực thi.
8. Dùng `fact_path: /tmp/custom-facts` trong task `ansible.builtin.setup`, đảm bảo đường dẫn nằm trên **managed node**.

### Bài vận dụng: quyết định khi nào dùng local facts

Bạn vận hành nhóm `web` gồm 20 máy. Inventory đang lưu `web_version_expected` là phiên bản ứng dụng phải triển khai. Có một tool trên mỗi máy có thể báo phiên bản thực tế đang cài đặt.

Hãy đề xuất nguồn dữ liệu cho hai giá trị:

- **Phiên bản mục tiêu:** nên đến từ repository/inventory và được review theo quy trình thay đổi.
- **Phiên bản quan sát trên host:** có thể đến từ một executable local fact đáng tin cậy hoặc một task kiểm tra trạng thái phù hợp.

Sau đó dùng `ansible.builtin.assert` hoặc cơ chế kiểm chứng thích hợp để so sánh. Không ghi ngược giá trị quan sát thành "phiên bản mục tiêu" rồi xem đó là trạng thái mong muốn.

## 12. Checklist trước khi dùng custom facts trong dự án thật

- [ ] Xác định dữ liệu nào cần lấy từ máy đích và dữ liệu nào phải được quản lý trong inventory hoặc repository.
- [ ] Tên file local fact kết thúc bằng `.fact` và ánh xạ rõ sang khóa dưới `ansible_local`.
- [ ] JSON/INI tĩnh có quyền **không thực thi**; script có shebang, executable bit và chỉ in JSON hợp lệ trên stdout.
- [ ] Thư mục mặc định `/etc/ansible/facts.d` hoặc `fact_path` tùy chỉnh tồn tại trên **đúng managed node**.
- [ ] File và thư mục có owner, group, mode phù hợp; script fact không bị người không đáng tin cậy chỉnh sửa.
- [ ] Tên khóa và kiểu dữ liệu JSON/INI nhất quán với task/role đang sử dụng.
- [ ] Đã gọi `ansible.builtin.setup` **sau** khi cài hoặc cập nhật file `.fact`.
- [ ] Các task bắt buộc có dữ liệu được bảo vệ bằng `assert`, kèm thông báo lỗi dễ hiểu.
- [ ] Không lưu mật khẩu, token hoặc khóa riêng trong facts; quản lý secrets bằng Vault hoặc công cụ tương ứng.
- [ ] Đã kiểm tra trên một host/lab rồi mới áp dụng nhiều host, đặc biệt với executable facts và `become`.
- [ ] Đã xét ảnh hưởng của fact caching, độ mới dữ liệu và thời gian thực thi của script fact.
- [ ] Đã xác nhận sự khác biệt giữa metadata **được host báo về** và cấu hình **được inventory yêu cầu**.

**Ghi nhớ:** Custom local facts là cách đưa metadata của managed node vào Ansible thông qua **tệp `.fact`** và namespace **`ansible_facts['ansible_local']`**. Quản lý chúng bằng modules idempotent, thu thập lại sau khi thay đổi, kiểm soát quyền và phân biệt rõ dữ liệu quan sát với trạng thái mong muốn sẽ giúp các playbook, roles và công việc vận hành nhiều máy có thể kiểm tra và tái lập.

