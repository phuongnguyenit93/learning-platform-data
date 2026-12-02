# Kiểm tra cú pháp và liệt kê host hoặc task trước khi chạy playbook Ansible

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Dùng `ansible-playbook --syntax-check` để phát hiện một số lỗi YAML, cấu trúc playbook và tham chiếu nội dung trước khi chạy task trên máy đích.
- Dùng `--list-hosts` để biết **play nào sẽ nhắm tới những host nào**, và `--list-tasks` để xem **những task nào có thể được liệt kê trước khi thực thi**.
- Phân biệt `--list-tags`, `--tags`, `--skip-tags` và `--limit` trong việc kiểm soát phạm vi chạy playbook.
- Giải thích giới hạn của các bước kiểm tra tĩnh khi playbook có biến Jinja2, inventory động, `include_tasks`, điều kiện hoặc dữ liệu chỉ có lúc chạy.
- Xây dựng quy trình kiểm tra trước thay đổi phù hợp với hệ thống DevOps quản lý nhiều máy bằng inventory, playbook, module, roles và collections.

## 1. Tại sao cần kiểm tra trước khi chạy?

Giả sử một playbook có nhiệm vụ cài gói, cập nhật tệp cấu hình rồi quản lý dịch vụ trên 30 máy. Nếu người vận hành chỉ gõ:

```bash
ansible-playbook -i inventories/production/hosts.yml playbooks/site.yml
```

Ansible có thể bắt đầu tác động tới host nếu playbook hợp lệ và việc kết nối thành công. Một lỗi nhỏ như chọn nhầm inventory, ghi sai tên nhóm hay thêm task phá vỡ cấu hình có thể gây ảnh hưởng trên nhiều máy.

Đối với module tự động hóa cấu hình hạ tầng bằng Ansible, **kiểm tra trước khi chạy** là bước đưa thay đổi từ ý định trong Git tới phạm vi thực tế mà Ansible có thể tác động. Có ba câu hỏi cơ bản:

1. **Playbook có được Ansible phân tích cú pháp không?** → `--syntax-check`.
2. **Playbook sẽ chọn những host nào?** → `--list-hosts`.
3. **Playbook thể hiện những task nào?** → `--list-tasks`.

Các tùy chọn này phục vụ **kiểm tra trước thực thi**, không trực tiếp cài gói, ghi tệp hay restart dịch vụ trên managed node. Tuy nhiên, chúng có thể đọc cấu hình, role, collection hoặc kích hoạt truy vấn inventory plugin ở control node. Vì thế cần phân biệt “không chạy task lên host” với “hoàn toàn không có tác động hay phụ thuộc bên ngoài”.

| Công cụ | Trả lời câu hỏi | Điều **không** chứng minh |
| --- | --- | --- |
| `--syntax-check` | Playbook có phân tích được về cú pháp/cấu trúc không? | Máy kết nối được, quyền đủ, module chạy thành công, cấu hình ứng dụng đúng |
| `--list-hosts` | Mỗi play đang nhắm tới những host nào sau khi xử lý inventory và giới hạn? | Những task nào thực sự sẽ thay đổi máy |
| `--list-tasks` | Những task được Ansible nhận diện và liệt kê trước lúc chạy là gì? | Đường thực thi động, tác dụng phụ, task có bị skip lúc chạy không |
| `--list-tags` | Những tag nào được nhận diện ở thời điểm liệt kê? | Tất cả các tag của nội dung chỉ sinh ra lúc chạy |
| `--check --diff` | Một số module dự kiến tạo thay đổi gì khi mô phỏng? | Mọi lỗi runtime, tính an toàn tuyệt đối hoặc khả năng rollback |

## 2. Dựng ví dụ xuyên suốt bài

Ta dùng một dự án nhỏ với hai nhóm máy: `web` và `workers`. Ví dụ dành cho máy Ubuntu/Debian đã có SSH, Python tương thích và quyền nâng cao nếu chạy các task hệ thống.

### 2.1. Cấu trúc thư mục

```text
ansible-demo/
├── inventories/
│   ├── staging/
│   │   └── hosts.yml
│   └── production/
│       └── hosts.yml
└── playbooks/
    └── site.yml
```

Các tên tệp và thư mục là quy ước minh họa. Trong dự án nhiều role, có thể bổ sung `roles/`, `collections/`, `group_vars/`, `host_vars/` và `requirements.yml` theo trách nhiệm. Các bước kiểm tra dưới đây vẫn áp dụng khi cấu trúc dự án lớn hơn.

### 2.2. Inventory staging

Nội dung `inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-stg-01:
          ansible_host: 192.0.2.11
          ansible_user: deploy
        web-stg-02:
          ansible_host: 192.0.2.12
          ansible_user: deploy
    workers:
      hosts:
        worker-stg-01:
          ansible_host: 192.0.2.21
          ansible_user: deploy
```

Nội dung `inventories/production/hosts.yml` dùng tên host khác để dễ đối chiếu:

```yaml
---
all:
  children:
    web:
      hosts:
        web-prod-01:
          ansible_host: 198.51.100.11
          ansible_user: deploy
        web-prod-02:
          ansible_host: 198.51.100.12
          ansible_user: deploy
    workers:
      hosts:
        worker-prod-01:
          ansible_host: 198.51.100.21
          ansible_user: deploy
```

Các địa chỉ thuộc dải IP dành cho tài liệu; hãy thay bằng IP hoặc DNS của máy thử nghiệm thật. Việc **cùng dùng tên nhóm `web` và `workers`** giữa staging/production cho phép một playbook áp dụng trên nhiều môi trường qua lựa chọn `-i` mà không ghi cứng địa chỉ host vào code.

### 2.3. Playbook có hai play và tag

Tạo `playbooks/site.yml`:

```yaml
---
- name: Chuẩn bị nhóm web
  hosts: web
  gather_facts: false
  become: true

  tasks:
    - name: Kiểm tra khả năng chạy module trên web
      ansible.builtin.ping:
      tags:
        - verify

    - name: Bảo đảm thư mục demo có mặt
      ansible.builtin.file:
        path: /opt/ansible-demo
        state: directory
        owner: root
        group: root
        mode: "0755"
      tags:
        - configure

    - name: Ghi dấu máy được quản lý
      ansible.builtin.copy:
        dest: /opt/ansible-demo/managed.txt
        content: "Managed by Ansible\n"
        owner: root
        group: root
        mode: "0644"
      tags:
        - configure

- name: Kiểm tra nhóm workers
  hosts: workers
  gather_facts: false

  tasks:
    - name: Kiểm tra khả năng chạy module trên worker
      ansible.builtin.ping:
      tags:
        - verify
```

Play đầu chọn `web` và có ba task. Play thứ hai chọn `workers` và có một task. Hai nhóm cùng được mô tả trong inventory; `become: true` chỉ đặt ở play dành cho web vì tạo thư mục và tệp dưới `/opt` thường cần quyền quản trị. `ping` trong Ansible là phép thử kết nối và khả năng thực thi module Python trên managed node, không phải ICMP ping.

**Lưu ý thực hành:** `copy` cần thư mục `/opt/ansible-demo` có sẵn; playbook chạy thật theo thứ tự sẽ tạo thư mục trước. Trong check mode trên máy hoàn toàn mới, thư mục có thể chưa được tạo, khiến task `copy` sau đó không mô phỏng đầy đủ. Đây là giới hạn có chủ đích để minh họa cách kiểm tra tĩnh và mô phỏng khác nhau.

## 3. Kiểm tra cú pháp với `--syntax-check`

Từ thư mục gốc `ansible-demo/`, thực hiện:

```bash
ansible-playbook \
  -i inventories/staging/hosts.yml \
  playbooks/site.yml \
  --syntax-check
```

Khi Ansible có thể phân tích playbook, kết quả thường chứa đường dẫn tệp playbook, ví dụ:

```text
playbook: playbooks/site.yml
```

Đây là đầu ra **minh họa**, không phải kết quả thực thi trên hạ tầng thật. Nếu có YAML sai thụt lề, sai cấu trúc play hoặc tham chiếu role/import không tìm thấy tại thời điểm phân tích, kiểm tra có thể thất bại với thông báo lỗi.

### 3.1. Những lỗi dễ phát hiện

YAML phụ thuộc vào thụt lề. Ví dụ sau **sai cú pháp hoặc cấu trúc**, chỉ dùng để nhận biết:

```yaml
---
- name: Ví dụ lỗi cấu trúc
  hosts: web
  tasks:
    - name: Tạo thư mục
    ansible.builtin.file:
      path: /opt/demo
      state: directory
```

Dòng `ansible.builtin.file` không được thụt vào bên trong cùng đối tượng task như dự định. `--syntax-check` có thể báo không phân tích được playbook này. Cách sửa là:

```yaml
---
- name: Ví dụ đã sửa
  hosts: web
  tasks:
    - name: Tạo thư mục
      ansible.builtin.file:
        path: /opt/demo
        state: directory
```

Ngoài lỗi thụt lề, kiểm tra có thể chỉ ra cấu trúc sai kiểu dữ liệu, cú pháp YAML lỗi và một số tham chiếu tĩnh không hợp lệ.

### 3.2. Những điều syntax check chưa đảm bảo

Một playbook vượt qua `--syntax-check` **không đồng nghĩa triển khai được**. Kiểm tra này chưa xác nhận:

- Host SSH/WinRM kết nối được, có Python interpreter, tài khoản có quyền `sudo` hoặc cơ chế `become` phù hợp.
- Module được gọi khi chạy sẽ thành công trên hệ điều hành thực tế, package repository truy cập được hay dịch vụ có tồn tại.
- Biến, dữ liệu Jinja2 và các điều kiện động lúc chạy đều có giá trị hợp lệ.
- Những tệp/đường dẫn phía máy đích tồn tại đúng trạng thái; ví dụ đường dẫn ghi bởi task `copy`.
- Nginx, ứng dụng hoặc thay đổi hạ tầng có hoạt động ổn định sau deploy.

Với `import_tasks` hay `import_role`, nội dung được nhập **tĩnh** thường được phân tích sớm; `include_tasks` và `include_role` là các cơ chế **động**, nên một phần nội dung chỉ được nạp lúc task thực thi. Thậm chí cú pháp hợp lệ không chứng minh logic hoặc dependency của các bước này đúng trong mọi nhánh.

Syntax check cũng có thể phụ thuộc phiên bản `ansible-core`, module trong collection đã cài, file role, inventory plugin hoặc lookup được sử dụng. Vì thế kết quả có ý nghĩa trong **môi trường kiểm tra cụ thể**; pipeline nên kiểm soát phiên bản Ansible và phụ thuộc để tránh tình trạng “máy kỹ sư pass, CI fail”.

## 4. Liệt kê host với `--list-hosts`

Lệnh:

```bash
ansible-playbook \
  -i inventories/staging/hosts.yml \
  playbooks/site.yml \
  --list-hosts
```

Với dữ liệu ví dụ, phần host list về mặt nội dung sẽ tương ứng:

```text
play #1 (web): Chuẩn bị nhóm web
  hosts (2):
    web-stg-01
    web-stg-02

play #2 (workers): Kiểm tra nhóm workers
  hosts (1):
    worker-stg-01
```

Ký hiệu và định dạng đầu ra có thể khác giữa các phiên bản Ansible; điểm cần kiểm tra là **tên play, pattern host và danh sách host thực tế sau khi giải inventory**.

### 4.1. `hosts:` và `-i` phối hợp ra sao?

Trong playbook, `hosts: web` là **host pattern**; trong dòng lệnh, `-i inventories/staging/hosts.yml` chỉ **nguồn inventory**. Nếu đổi sang production:

```bash
ansible-playbook \
  -i inventories/production/hosts.yml \
  playbooks/site.yml \
  --list-hosts
```

Nhóm `web` lúc này gồm `web-prod-01` và `web-prod-02`. Playbook không đổi nhưng **tập máy đích đã đổi**. Do đó, luôn xác nhận tùy chọn `-i` và output trước khi dùng cùng playbook trên production.

Nếu nguồn inventory là **plugin động** (ví dụ cloud inventory), lệnh `--list-hosts` có thể truy vấn API để lấy máy đang phù hợp bộ lọc. Nó không chạy task trên managed node, nhưng danh sách có thể khác khi autoscaling thay đổi hoặc cache hết hạn. Nên lưu dấu vết về nguồn và thời điểm truy vấn trong pipeline.

### 4.2. Giới hạn tập host với `--limit`

Để kiểm tra chỉ một web host:

```bash
ansible-playbook \
  -i inventories/staging/hosts.yml \
  playbooks/site.yml \
  --limit web-stg-01 \
  --list-hosts
```

`--limit` là điều kiện bổ sung cho lựa chọn của từng play: play `web` còn `web-stg-01`; play `workers` không còn máy nào. Giới hạn **không thêm máy vào một play** vốn không chọn máy đó.

Một số trường hợp:

| Lựa chọn | Phạm vi thu được |
| --- | --- |
| `hosts: web`, không `--limit` | Tất cả host trong nhóm `web` thuộc inventory đang chọn |
| `hosts: web`, `--limit web-stg-01` | Chỉ `web-stg-01` nếu thuộc nhóm `web` |
| `hosts: workers`, `--limit web-stg-01` | Không có host |
| `hosts: web`, `--limit 'web-stg-01,web-stg-02'` | Hai máy staging nếu đều thuộc nhóm `web` |
| `hosts: web`, `--limit 'web:&staging'` | Giao của hai nhóm khi inventory thực sự có nhóm `staging` |

Host pattern Ansible hỗ trợ phép kết hợp, giao và loại trừ nhóm; nên kiểm tra cú pháp và kết quả bằng `--list-hosts` thay vì đoán cách phân giải một biểu thức phức tạp.

### 4.3. Phân biệt `ansible-inventory` và `--list-hosts`

`ansible-inventory` hiển thị **nguồn dữ liệu inventory**:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
```

`--list-hosts` hiển thị **host được chọn bởi từng play trong playbook**, có xét giới hạn như `--limit`. Inventory có mười nhóm máy nhưng playbook chỉ nhắm nhóm `web` thì hai lệnh cung cấp góc nhìn khác nhau.

`ansible-inventory --list` có thể xuất cả metadata và host variables; các giá trị trong inventory đôi khi nhạy cảm. Chỉ lưu đầu ra đầy đủ vào hệ thống log được kiểm soát và tránh in token hoặc mật khẩu dưới dạng rõ.

### 4.4. Nếu danh sách host bằng 0

Một play có thể không khớp host nào. Trước khi nghĩ playbook an toàn để chạy, kiểm tra:

1. Đường dẫn `-i` có trỏ đúng inventory và đúng môi trường không?
2. Nhóm `web` có bị đặt thành tên khác, ví dụ `webservers`, hay toàn bộ host đang nằm ngoài nhóm?
3. `--limit` có loại hết host không?
4. Với inventory động, tag/filter/region/credential/cache có làm nguồn trả 0 host không?

Một lần chạy bỏ qua hết host **không có nghĩa cấu hình mong muốn đã được áp dụng**. Trong tự động hóa CI/CD, cần có bước xác nhận tập host dự kiến; việc coi “không có host nào” là lỗi hay trường hợp hợp lệ phải được quyết định rõ theo quy trình triển khai.

## 5. Liệt kê task với `--list-tasks`

Lệnh:

```bash
ansible-playbook \
  -i inventories/staging/hosts.yml \
  playbooks/site.yml \
  --list-tasks
```

Với playbook mẫu, những task có thể được liệt kê gồm:

| Play | Tên task | Module |
| --- | --- | --- |
| Chuẩn bị nhóm web | Kiểm tra khả năng chạy module trên web | `ansible.builtin.ping` |
| Chuẩn bị nhóm web | Bảo đảm thư mục demo có mặt | `ansible.builtin.file` |
| Chuẩn bị nhóm web | Ghi dấu máy được quản lý | `ansible.builtin.copy` |
| Kiểm tra nhóm workers | Kiểm tra khả năng chạy module trên worker | `ansible.builtin.ping` |

Task names giúp người review nhận ra ý định triển khai mà chưa cần thực thi task trên máy. Vì vậy nên đặt tên theo **trạng thái hoặc mục đích cần đạt**, ví dụ “Bảo đảm thư mục demo có mặt”, thay vì tên chung chung “Run command”.

### 5.1. Danh sách task không phải lịch thực thi chính xác

`--list-tasks` không thể mô tả mọi điều xảy ra khi chạy:

- Task có `when:` có thể được liệt kê nhưng **bị bỏ qua** khi điều kiện không thỏa lúc thực thi.
- Một task chứa vòng lặp `loop:` có thể xuất hiện một lần trong danh sách nhưng khi chạy thực hiện nhiều lần theo danh sách phần tử.
- Các task dùng `include_tasks`, `include_role` có thể chỉ được xác định đầy đủ khi được nạp động; danh sách tĩnh **không nhất thiết liệt kê task bên trong**.
- Handler được kích hoạt bằng `notify` khi có thay đổi; `--list-tasks` không thể khẳng định handler sẽ được chạy hay không.
- Task có thể bị thay đổi bởi tag, `--start-at-task`, `--skip-tags` và các điều kiện runtime.
- Chiến lược thực thi và `serial`/`forks` ảnh hưởng cách task được chạy theo từng máy; danh sách không phải lịch chạy thực tế trên tất cả host.

Ví dụ:

```yaml
- name: Chỉ cấu hình Nginx trên Debian
  ansible.builtin.apt:
    name: nginx
    state: present
  when: ansible_facts['os_family'] == 'Debian'
```

Task vẫn có thể xuất hiện trong `--list-tasks`, nhưng điều kiện `when` chỉ được đánh giá khi Ansible có facts lúc chạy. Nếu play đặt `gather_facts: false` mà không có nguồn facts tương ứng, chính task này còn có thể lỗi. Liệt kê task **không kiểm chứng** biến `ansible_facts` tồn tại.

### 5.2. Import tĩnh và include động

Ví dụ file `playbooks/site.yml` có thể chứa:

```yaml
- name: Nạp các task cài đặt theo cách tĩnh
  ansible.builtin.import_tasks: install.yml

- name: Nạp task theo điều kiện lúc chạy
  ansible.builtin.include_tasks: "{{ extra_tasks_file }}"
  when: run_extra_tasks | default(false) | bool
```

Đây là **đoạn minh họa**, không nằm trong playbook mẫu chạy được ở mục 2; để sử dụng thật phải có `install.yml` và giá trị biến phù hợp.

- `import_tasks` là **static import**: Ansible phân tích và mở rộng nội dung tại thời điểm xử lý playbook; các task bên trong thường hiện trong danh sách.
- `include_tasks` là **dynamic include**: nội dung phụ thuộc lần chạy, có thể sử dụng biến/điều kiện để quyết định file, nên lệnh liệt kê không thể thay thế kiểm thử nhánh đó.

Đây là lý do một danh sách `--list-tasks` ngắn vẫn có thể dẫn tới nhiều thao tác khi thực thi. Trong pipeline, cần kết hợp review những file include, role và template liên quan, đồng thời chạy thử trên môi trường đại diện.

## 6. Liệt kê và lọc task bằng tags

Tag giúp người vận hành chủ động chọn phần công việc. Playbook mẫu có hai tag `verify` và `configure`.

### 6.1. Xem tag được phát hiện

```bash
ansible-playbook \
  -i inventories/staging/hosts.yml \
  playbooks/site.yml \
  --list-tags
```

Với cấu trúc tĩnh của ví dụ, bạn sẽ thấy các tag `verify` và `configure`. Phạm vi tag được liệt kê có giới hạn với nội dung nạp động, tương tự `--list-tasks`.

### 6.2. Xem danh sách task theo tag dự định chạy

```bash
# Xem các task có tag verify.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --tags verify --list-tasks

# Xem các task được chọn khi bỏ qua tag configure.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --skip-tags configure --list-tasks
```

`--tags verify` yêu cầu chỉ chạy những task được chọn theo cơ chế tag của Ansible (cùng các trường hợp tag đặc biệt); `--skip-tags configure` yêu cầu loại các task mang tag đó. Khi chạy thật mà không đặt bộ lọc tag, các task thông thường trong ví dụ đều đủ điều kiện chạy.

**Không đồng nhất tags với giới hạn host:** `--tags` lọc **task**, còn `--limit` lọc **host**. Nếu muốn kiểm tra kết hợp một task xác minh trên một máy, dùng cả hai:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml \
  --limit web-stg-01 \
  --tags verify \
  --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml \
  --limit web-stg-01 \
  --tags verify \
  --list-tasks
```

Hai câu lệnh giải đáp hai câu hỏi khác nhau. `--list-hosts` chủ yếu thể hiện tập host của play, không phải bản kê những host sẽ có thay đổi; nếu play không có task nào được chọn theo tag trong một cấu hình phức tạp, hãy xem cả `--list-tasks` và kết quả chạy thực tế.

Ansible còn có tag đặc biệt `always` và `never`. Task gắn `always` thông thường được chọn ngay cả khi chỉ định bộ lọc tag khác, trừ khi bị bỏ qua theo cơ chế tag; `never` thường chỉ chạy khi được chọn tường minh theo tag liên quan. Với role và import/include, tag có thể kế thừa hoặc áp dụng theo cách khác nhau. Khi phụ thuộc vào hành vi tag, kiểm tra tài liệu phiên bản Ansible đang dùng và chạy thử trên playbook thực tế.

## 7. Quy trình kiểm tra trước khi chạy một thay đổi

Một quy trình có thể áp dụng cho môi trường staging và sau đó dùng làm cơ sở đánh giá production:

```mermaid
flowchart TD
    A["Chọn commit, inventory và playbook"] --> B["ansible-inventory --graph"]
    B --> C["ansible-playbook --syntax-check"]
    C --> D["ansible-playbook --list-hosts"]
    D --> E["ansible-playbook --list-tasks / --list-tags"]
    E --> F{"Phạm vi và logic có đúng?"}
    F -->|"Chưa"| G["Sửa inventory/playbook hoặc giới hạn"]
    G --> B
    F -->|"Đúng"| H["--check --diff khi module hỗ trợ"]
    H --> I["Chạy thử trên host/nhóm nhỏ"]
    I --> J["Xác minh thực tế, triển khai theo đợt"]
```

### 7.1. Bộ lệnh cho một lần preflight

Thực hiện tại gốc dự án, chọn inventory rõ ràng:

```bash
# Xác nhận nguồn inventory và nhóm máy.
ansible-inventory -i inventories/staging/hosts.yml --graph

# Kiểm tra việc Ansible phân tích playbook.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check

# Xem host được chọn bởi từng play.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

# Xem những task mà Ansible có thể liệt kê.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-tasks

# Kiểm tra các tag có thể chọn.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-tags
```

Thực tế nên lưu **commit**, **đường dẫn inventory**, **phiên bản Ansible/collections**, **bộ lọc host/tag** và **danh sách host được chọn** làm bằng chứng trước khi cho phép pipeline thực thi. Không nhất thiết phải lưu toàn bộ `--list` của inventory nếu nó chứa biến nhạy cảm.

### 7.2. Xem trước thay đổi với check mode

Khi đã xác định đúng phạm vi:

```bash
ansible-playbook \
  -i inventories/staging/hosts.yml \
  playbooks/site.yml \
  --limit web-stg-01 \
  --check \
  --diff
```

`--check` đề nghị module mô phỏng thay đổi trên máy đích nếu có hỗ trợ; `--diff` đề nghị hiển thị khác biệt của những module hỗ trợ. Đây **khác** với `--syntax-check`/`--list-*`: check mode thường vẫn cần kết nối tới máy đích và có thể chạy logic để xác định trạng thái hiện tại.

**Cảnh báo phạm vi kỹ thuật:** Ansible không bảo đảm mọi module hỗ trợ check mode hoặc không gây tác dụng phụ nếu task được viết không phù hợp. Ví dụ các lệnh shell/command được điều khiển bằng điều kiện có thể không mô phỏng như mong đợi; script ngoài hoặc plugin tùy biến cũng phải được đánh giá riêng.

Trong ví dụ, nếu `/opt/ansible-demo` chưa tồn tại, task tạo thư mục ở check mode chỉ dự đoán thay đổi và có thể không tạo thư mục thật. Task `copy` phía sau vì thế có thể gặp lỗi hoặc không dự đoán đầy đủ. Nếu xảy ra, cần diễn giải là **giới hạn của mô phỏng phụ thuộc trạng thái**, không khẳng định lần chạy thật chắc chắn lỗi theo cùng cách. Chạy thử trên máy thử nghiệm có thể khôi phục để xác nhận kết quả cuối cùng.

`--diff` có thể in nội dung tệp và dữ liệu nhạy cảm vào terminal hoặc log pipeline. Không dùng tùy chọn này một cách vô thức cho task xử lý mật khẩu, private key hoặc token; bảo vệ dữ liệu bằng Vault/secret manager và đánh giá `no_log: true` cho những task cần che đầu ra.

### 7.3. Chạy thật có kiểm soát

Sau khi review và chạy thử:

```bash
# Trước tiên chạy trên đúng một web host staging.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit web-stg-01

# Nếu kết quả đúng, mới cân nhắc nhóm web staging.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit web
```

Cùng lệnh nhưng khi chuyển sang inventory production, hãy lặp lại ít nhất kiểm tra host, task, tag và kết quả mô phỏng. Với nhiều máy production, playbook có thể sử dụng `serial` để chia đợt và có quy trình xác nhận ứng dụng giữa các đợt; `--list-hosts` không tự áp đặt thứ tự triển khai tuần tự.

## 8. Các trường hợp dễ nhầm lẫn

### 8.1. Cú pháp đúng nhưng chạy sai máy

`--syntax-check` có thể báo hợp lệ khi người dùng chọn sai inventory. Lỗi này không thuộc cú pháp YAML. Chỉ kiểm tra `--list-hosts` trên **đúng lệnh có `-i` và `--limit` tương ứng với lần chạy thật** mới làm rõ đối tượng tác động.

### 8.2. Có đúng host nhưng không biết task nào được chọn

`--list-hosts` không chứng minh nội dung playbook phù hợp. Nếu một tag `configure` bị chọn trong khi bạn chỉ định kiểm tra kết nối, task ghi tệp vẫn có thể chạy khi thực thi. Hãy dùng `--list-tasks` với cùng `--tags`/`--skip-tags` và kiểm tra tên task.

### 8.3. Task được liệt kê nhưng lúc chạy bị skip

Các điều kiện `when`, kiểm tra OS, tag đặc biệt và trạng thái host khiến task bị skip. Danh sách `--list-tasks` là kết quả phân tích trước chạy, không phải cam kết task đó sẽ thay đổi hệ thống.

### 8.4. Danh sách task không hiển thị mọi thao tác của role

Role có thể dùng `include_tasks`, `include_role`, loop, block hoặc handler. Những thành phần nạp động/được kích hoạt theo thay đổi có thể không hiển thị đầy đủ trong `--list-tasks`. Vì vậy vẫn cần review role, collection, template và các nhánh logic liên quan.

### 8.5. Không có host nào nhưng pipeline vẫn báo xong

Một pipeline chỉ dựa vào mã thoát của `--list-hosts` có thể bỏ sót trường hợp inventory rỗng hoặc filter sai. Trước triển khai, xác định số máy mong đợi và xem “không có host” là trạng thái hợp lệ hay cần chặn. Với nguồn inventory động, nên cân nhắc snapshot có kiểm soát nếu đợt triển khai đòi hỏi tập host cố định.

### 8.6. Lỗi ở dependency hoặc phiên bản khác nhau giữa hai môi trường

Role/collection có thể hoạt động ở máy kỹ sư nhưng thiếu dependency ở runner CI, hoặc phiên bản Ansible phân tích cú pháp/đường dẫn khác. Cần quản lý `requirements.yml`, môi trường Python của control node và các biến cấu hình. Không suy rằng `--syntax-check` trên một môi trường xác nhận mọi môi trường còn lại.

## 9. Bảng xử lý sự cố nhanh

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `ERROR! Syntax Error` | YAML sai thụt lề, dấu ngoặc/nháy hoặc cấu trúc không hợp lệ | Mở đúng dòng thông báo, sửa YAML rồi chạy lại `--syntax-check` |
| `couldn't resolve module/action` | Sai tên FQCN, thiếu collection hoặc plugin không sẵn sàng | Kiểm tra module, phiên bản `ansible-core` và collection đã cài |
| `the role ... was not found` | Role/đường dẫn tìm role không đúng | Kiểm tra `roles_path`, cấu trúc dự án, role/collection dependency |
| `Could not match supplied host pattern` | Inventory không có nhóm/host đó hoặc nguồn dữ liệu lỗi | Kiểm tra `ansible-inventory --graph`, tên nhóm, tag/filter |
| `--list-hosts` hiển thị máy production khi tưởng là staging | Sai `-i` hoặc inventory trộn môi trường | Chọn inventory tường minh, xem lại config/default và nguồn host |
| `--list-hosts` rỗng khi có `--limit` | Điều kiện giới hạn không giao với host pattern của play | Kiểm tra biểu thức limit, dùng tên host hiện có |
| `--list-tasks` thiếu task trong file include | Task chỉ được tải bằng `include_tasks`/`include_role` khi chạy | Review file include, chạy thử với dữ liệu cụ thể |
| `--list-tags` thiếu tag dự kiến | Tag nằm trong nội dung nạp động hoặc viết sai | Xem tag trên task/role/include, kiểm tra nguồn thực tế |
| `--syntax-check` pass nhưng task `copy` fail | Đường dẫn/permission phía host sai hoặc điều kiện chưa đạt | Kiểm tra kết nối, quyền, trạng thái host và dependency task |
| `--check` fail trong khi playbook thật có thể chạy | Task phụ thuộc trạng thái do task trước tạo nhưng check mode không tạo | Kiểm tra khả năng hỗ trợ check mode; thử trên máy staging đã chuẩn bị |
| Danh sách host của inventory plugin thay đổi giữa các lần kiểm tra | API, autoscaling, tag hoặc cache biến động | Kiểm tra nguồn/TTL và giữ snapshot hoặc hạn chế batch nếu cần |
| `--diff` làm lộ cấu hình nhạy cảm vào log | Task quản lý tệp bí mật nhưng không che output | Hạn chế diff, bảo vệ log và dùng cơ chế che dữ liệu thích hợp |

## 10. Bài tập thực hành

**Bài 1 — Ba câu hỏi trước triển khai.** Với `inventories/staging/hosts.yml` và `playbooks/site.yml` ở ví dụ, hãy viết lệnh để (a) kiểm tra cú pháp, (b) liệt kê host, (c) liệt kê task. Mỗi lệnh trả lời câu hỏi nào? Vì sao không thể chỉ dùng một lệnh?

**Bài 2 — Thay đổi inventory.** Khi đổi `-i inventories/staging/hosts.yml` sang `-i inventories/production/hosts.yml` nhưng giữ nguyên playbook, tập host thay đổi thế nào? Có cần sửa `hosts: web` trong playbook không?

**Bài 3 — Host pattern và `--limit`.** Dùng `--limit worker-stg-01` với playbook mẫu. Play `web` và play `workers` còn những host nào? Viết lệnh xác minh trước khi chạy.

**Bài 4 — Tag lọc task.** Chỉ muốn chạy task kiểm tra kết nối có tag `verify` trên `web-stg-01`. Hãy viết lệnh liệt kê host, lệnh liệt kê task và lệnh chạy thật (khi đã được phép). Phân biệt vai trò của `--tags` với `--limit`.

**Bài 5 — Static import và dynamic include.** Tại sao `--list-tasks` có thể liệt kê task từ `import_tasks` nhưng không hiển thị hết task trong `include_tasks`? Hãy đề xuất một cách kiểm chứng nhánh dynamic include trước khi chạy production.

**Bài 6 — Check mode có giới hạn.** Ở máy staging mới, `--check --diff` báo lỗi ở task `copy` do thư mục `/opt/ansible-demo` chưa có. Điều đó có chứng minh playbook thật sai không? Nêu cách kiểm tra phù hợp để phân biệt lỗi logic với giới hạn mô phỏng.

**Gợi ý đối chiếu:** (1) lần lượt dùng `--syntax-check`, `--list-hosts`, `--list-tasks`; mỗi tùy chọn có phạm vi chứng minh khác nhau. (2) máy production thay thế staging do inventory đổi, tên nhóm giữ nguyên. (3) play `web` rỗng, play `workers` chỉ có `worker-stg-01`. (4) kết hợp `--limit web-stg-01 --tags verify`, sử dụng `--list-hosts` và `--list-tasks` trước khi bỏ cờ liệt kê để chạy. (5) static import được mở rộng sớm, dynamic include phụ thuộc runtime; review file và kiểm thử với dữ liệu tương ứng. (6) check mode chưa tạo thư mục; chạy thử trên máy có thể khôi phục, kiểm tra điều kiện đầu vào và quan sát kết quả thực tế.

## Tổng kết

`--syntax-check` giúp phát hiện lỗi phân tích cú pháp và cấu trúc ở thời điểm chuẩn bị; `--list-hosts` cho biết **máy nào được playbook nhắm tới**; `--list-tasks` và `--list-tags` giúp quan sát **các task/tag có thể nhận diện trước khi chạy**. Kết hợp chúng với inventory rõ ràng, `--limit`, bộ lọc tag và `--check --diff` khi phù hợp sẽ làm thay đổi dễ review hơn. Những lệnh kiểm tra này vẫn có giới hạn với nội dung động, điều kiện runtime và trạng thái thực của host. Quy trình DevOps đáng tin cậy cần tiếp tục bằng chạy thử trên máy đại diện, triển khai theo đợt và xác minh kết quả trước khi áp dụng cấu hình Ansible đồng nhất cho nhiều máy.
