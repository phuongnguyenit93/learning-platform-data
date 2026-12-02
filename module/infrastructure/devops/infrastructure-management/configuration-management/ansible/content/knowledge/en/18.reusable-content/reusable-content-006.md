# Gắn tags cho play, task, role và nội dung include trong Ansible

Trong tự động hóa cấu hình hạ tầng bằng Ansible, một playbook thường đảm nhiệm nhiều việc: cài gói, tạo người dùng, triển khai tệp cấu hình, quản lý dịch vụ và kiểm tra trạng thái. Khi vận hành nhiều máy, đôi khi ta chỉ muốn chạy phần cấu hình hoặc kiểm tra mà không thực hiện lại toàn bộ playbook. **Tags** cho phép đặt nhãn lên các phần của playbook rồi chọn hoặc bỏ qua chúng khi chạy.

Bài học thuộc chương **Tái sử dụng** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Kiến thức về tags kết nối trực tiếp với inventory, playbook, role, collection và quy trình kiểm tra thay đổi trong Ansible: ta có thể tái sử dụng cùng mã nguồn cho nhiều đợt triển khai, đồng thời chọn phạm vi tác vụ phù hợp với từng lần vận hành.

Sau bài này, bạn có thể:

- Gắn tag cho **task**, **block**, **play**, **role** và câu lệnh `import_*` hoặc `include_*`.
- Dự đoán tag nào được **kế thừa** xuống task và tag nào chỉ gắn với lệnh include.
- Kết hợp `--tags`, `--skip-tags`, `--list-tags`, `--list-tasks` để kiểm soát phần được chạy.
- Thiết kế playbook tái sử dụng và nhận diện các lỗi thường gặp với include động.

## 1. Tags dùng để làm gì?

Tag là tên nhãn do người viết playbook tự đặt, chẳng hạn `packages`, `configure`, `deploy`, `security`, `smoke`. Một task có thể có nhiều tag:

```yaml
- name: Cài gói Nginx
  ansible.builtin.package:
    name: nginx
    state: present
  tags:
    - packages
    - web
```

Khi chạy bình thường, task có tag vẫn được thực thi như các task khác. Tags **không mặc định tắt task**; chúng chỉ tham gia lọc khi dùng các tùy chọn CLI như:

```bash
ansible-playbook -i inventory.ini site.yml
ansible-playbook -i inventory.ini site.yml --tags packages
ansible-playbook -i inventory.ini site.yml --tags "packages,configure"
ansible-playbook -i inventory.ini site.yml --skip-tags deploy
ansible-playbook -i inventory.ini site.yml --tags configure --skip-tags risky
```

Ý nghĩa:

| Lệnh | Phạm vi lựa chọn |
| --- | --- |
| Không có `--tags` hoặc `--skip-tags` | Chạy các task đủ điều kiện thông thường, kể cả task có tag; ngoại lệ đáng chú ý là `never`. |
| `--tags packages` | Chọn những task có tag `packages` (cùng các xử lý đặc biệt như `always`). |
| `--tags "packages,configure"` | Chọn task mang **ít nhất một** trong hai tag. |
| `--skip-tags deploy` | Bỏ qua task có tag `deploy`. |
| Kết hợp `--tags` và `--skip-tags` | Task phải được chọn bởi `--tags` và không bị loại bởi `--skip-tags`. |

Tags là **cơ chế chọn tác vụ**, không phải cách khai báo thứ tự phụ thuộc. Nếu task B cần dữ liệu do task A tạo, việc chỉ chạy tag của B có thể gây lỗi. Tags cũng không thay cho phân quyền, Ansible Vault, `become` hoặc kiểm tra an toàn trước khi áp dụng thay đổi.

## 2. Gắn tag tại task, play và block

### 2.1. Gắn cho từng task

```yaml
---
- name: Cấu hình máy chủ ứng dụng
  hosts: app_servers
  become: true
  tasks:
    - name: Cài các gói cần thiết
      ansible.builtin.package:
        name:
          - nginx
          - curl
        state: present
      tags: [packages]

    - name: Tạo cấu hình Nginx
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        mode: "0644"
      tags: [configure, web]

    - name: Bảo đảm Nginx đang chạy
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
      tags: [service, web]
```

`--tags configure` chọn task tạo cấu hình; `--tags web` chọn cả task tạo cấu hình và task quản lý dịch vụ. Trong triển khai thực tế, bạn cần bổ sung handler để khởi động lại Nginx khi tệp cấu hình thay đổi; tag không tự thay thế cơ chế `notify`/handler.

### 2.2. Gắn cho toàn bộ play

```yaml
- name: Cấu hình lớp ứng dụng
  hosts: app_servers
  tags: [application]
  tasks:
    - name: Kiểm tra máy chủ trong play
      ansible.builtin.ping:

    - name: In tên inventory
      ansible.builtin.debug:
        var: inventory_hostname
```

Tag `application` **được kế thừa xuống các task trong play**. Vì vậy, `--tags application` có thể chọn cả hai task, dù từng task không khai báo tag riêng. Một task có tag `diagnostics` trong play này sẽ có cả `application` và `diagnostics` theo nghĩa lựa chọn.

Không nên gắn một tag quá rộng lên play nếu mục đích là dùng tag đó để chỉ chạy một bước nhỏ, vì tag ở play có thể làm nhiều task được chọn hơn dự kiến.

### 2.3. Gắn cho block

```yaml
- name: Các bước kiểm tra cơ bản
  tags: [verify]
  block:
    - name: Kiểm tra kết nối Ansible
      ansible.builtin.ping:

    - name: Kiểm tra thông tin hệ điều hành
      ansible.builtin.debug:
        var: ansible_facts.os_family
```

Tag trên block được áp dụng cho các task bên trong. Ví dụ này giả định play đã thu thập facts (`gather_facts: true` hoặc có bước lấy facts thích hợp). Có thể kết hợp tag chung ở block với tag cụ thể ở từng task.

## 3. Gắn tags cho role và nội dung import tĩnh

Role đóng gói task, handler, template, variable và các thành phần liên quan để có thể tái sử dụng giữa nhiều playbook. Với hai cách gọi role **tĩnh**, tag thường được kế thừa xuống các task của role.

### 3.1. Role trong khóa `roles:`

```yaml
---
- name: Chuẩn hóa máy chủ
  hosts: linux_servers
  become: true
  roles:
    - role: common
      tags: [baseline]
    - role: monitoring
      tags: [monitoring]
```

Với `--tags baseline`, các task thuộc role `common` được chọn vì chúng kế thừa tag `baseline`. Với `--tags monitoring`, các task thuộc role `monitoring` được chọn. Task trong role vẫn có thể khai báo thêm tag riêng, ví dụ `packages` hoặc `verify`.

### 3.2. `import_role` và `import_tasks`

```yaml
tasks:
  - name: Import role cấu hình SSH
    ansible.builtin.import_role:
      name: ssh_hardening
    tags: [security]

  - name: Import các bước chuẩn bị hệ thống
    ansible.builtin.import_tasks: tasks/prepare.yml
    tags: [prepare]
```

`import_role` và `import_tasks` là **import tĩnh**: Ansible khai triển nội dung được import khi xử lý playbook. Tag gắn vào câu lệnh import được áp dụng cho các task nằm trong nội dung import. Chẳng hạn, những task không khai báo tag trong `tasks/prepare.yml` vẫn có thể được chọn bằng `--tags prepare`.

Đây là đặc điểm khác biệt cốt lõi giữa `import_*` và `include_*` động.

## 4. Vì sao `include_tasks` và `include_role` cần xử lý khác?

`include_tasks` và `include_role` nạp nội dung **động trong lúc chạy**. Khi chỉ đặt `tags` ở task include, Ansible gắn tag cho **chính câu lệnh include**; các task bên trong không tự động nhận tag đó.

Xét ví dụ:

```yaml
# site.yml
- name: Nạp tác vụ triển khai
  ansible.builtin.include_tasks: tasks/deploy.yml
  tags: [deploy]
```

```yaml
# tasks/deploy.yml
- name: Thông báo đang triển khai
  ansible.builtin.debug:
    msg: "Bắt đầu triển khai"
```

Khi chạy `ansible-playbook ... --tags deploy`, câu lệnh include được chọn, nhưng task `debug` **không có tag `deploy`**, nên task đó không được chọn. Đây là lỗi dễ gặp khi chuyển từ `import_tasks` sang `include_tasks`.

Có hai cách phổ biến để xử lý.

### Cách A: Gắn tag vào các task bên trong và giữ include được truy cập

```yaml
# site.yml
- name: Nạp nhóm tác vụ ứng dụng
  ansible.builtin.include_tasks: tasks/application.yml
  tags: [always]
```

```yaml
# tasks/application.yml
- name: Cập nhật cấu hình ứng dụng
  ansible.builtin.debug:
    msg: "Cấu hình ứng dụng"
  tags: [configure]

- name: Kiểm tra ứng dụng
  ansible.builtin.debug:
    msg: "Kiểm tra ứng dụng"
  tags: [verify]
```

`--tags configure` vẫn đi qua câu lệnh include nhờ `always`, sau đó chỉ chọn task `configure` bên trong. `--tags verify` đi qua cùng include nhưng chọn task `verify`. Cách này phù hợp khi mỗi task con cần một nhãn khác nhau.

Lưu ý: `always` là tag đặc biệt; câu lệnh include thường được thực hiện ngay cả khi đang lọc theo tag khác, trừ khi nó bị bỏ qua có chủ đích (ví dụ `--skip-tags always`) hoặc không đáp ứng điều kiện thực thi khác.

### Cách B: Dùng `apply` để gắn chung một tag cho các task được include

```yaml
- name: Nạp nhóm tác vụ cấu hình
  ansible.builtin.include_tasks:
    file: tasks/configure.yml
    apply:
      tags:
        - configure
  tags:
    - configure
```

Ở đây có **hai vị trí cần chú ý**:

1. `tags` bên ngoài giúp chính task `include_tasks` được chọn khi chạy `--tags configure`.
2. `apply.tags` truyền tag `configure` cho các task được nạp từ `tasks/configure.yml`.

Nếu thiếu một trong hai, kết quả có thể không như mong muốn: include không được đi qua, hoặc đi qua nhưng task con không được chọn. Mẫu này phù hợp khi toàn bộ nội dung include cùng thuộc một nhóm thao tác.

### Áp dụng cho `include_role`

```yaml
- name: Nạp role cấu hình reverse proxy
  ansible.builtin.include_role:
    name: reverse_proxy
    apply:
      tags:
        - proxy
  tags:
    - proxy
```

`--tags proxy` chọn include động và các task trong role nhờ `apply`. Nếu muốn chọn **các tag riêng bên trong role** (ví dụ `packages` hoặc `verify`), có thể gắn `tags: [always]` cho `include_role` rồi khai báo tag tương ứng ở từng task của role, tương tự Cách A. Chỉ dùng `always` khi thật sự cần cho phép bộ lọc đi vào nội dung động.

### Bảng so sánh kế thừa tag

| Vị trí đặt tag | Task con tự kế thừa tag? | Cách sử dụng |
| --- | --- | --- |
| Trên task thông thường | Không có task con | Chọn một bước cụ thể. |
| Trên play | Có | Chọn các task thuộc play. |
| Trên block | Có | Chọn một nhóm task cùng mục đích. |
| Trên role trong `roles:` | Có | Chọn nội dung role theo nhãn chung. |
| Trên `import_tasks` / `import_role` | Có | Chọn nội dung nhập tĩnh. |
| Trên `include_tasks` / `include_role` | **Không, theo mặc định** | Chọn được lệnh include; dùng tag nội bộ hoặc `apply` cho task con. |

## 5. Tags đặc biệt: `always` và `never`

Ansible có hai tag dành cho các tình huống chọn tác vụ đặc biệt:

**`always`** làm task được chọn ngay cả khi đang dùng `--tags` để chạy một nhóm khác. Có thể bỏ qua nó với `--skip-tags always`. Ví dụ:

```yaml
- name: Kiểm tra điều kiện đầu vào
  ansible.builtin.assert:
    that:
      - inventory_hostname is defined
  tags: [always]
```

**`never`** làm task bị bỏ qua trong các lần chạy thông thường. Task có `never` chỉ được chọn khi yêu cầu rõ tag `never` **hoặc một tag khác cùng gắn trên task**:

```yaml
- name: Chạy bước bảo trì có chủ đích
  ansible.builtin.debug:
    msg: "Bước bảo trì chỉ chạy khi được chọn"
  tags: [never, maintenance]
```

Task trên chạy khi dùng `--tags maintenance` hoặc `--tags never`, và không chạy chỉ vì gọi playbook bình thường. Vì vậy, đừng hiểu `never` như một chốt bảo vệ tuyệt đối: một tag khác trên cùng task vẫn có thể kích hoạt nó. Với thao tác nguy hiểm, cần thêm điều kiện kiểm soát, quyền truy cập và bước xác nhận phù hợp với quy trình vận hành.

Cũng có các tên lựa chọn đặc biệt trên CLI như `--tags all`, `--tags tagged` và `--tags untagged`. Khi xây dựng quy trình tự động, nên kiểm tra đầu ra thực tế và nhớ rằng `always`/`never` có quy tắc riêng.

## 6. Ví dụ thực hành chạy được trên localhost

Ví dụ sau minh họa **task trực tiếp**, **role qua `roles:`**, **import tĩnh** và **include động** mà không thay đổi cấu hình máy. Tất cả task dùng `ansible.builtin.debug`, nên phù hợp để quan sát cơ chế lọc tag trước khi thay bằng module triển khai thật.

Tạo cấu trúc:

```text
tag-lab/
├── inventory.ini
├── site.yml
├── tasks/
│   ├── static.yml
│   └── dynamic.yml
└── roles/
    └── audit/
        └── tasks/
            └── main.yml
```

**`inventory.ini`**

```ini
[demo]
localhost ansible_connection=local
```

**`site.yml`**

```yaml
---
- name: Thực hành chọn nội dung bằng tag
  hosts: demo
  gather_facts: false

  roles:
    - role: audit
      tags: [audit]

  tasks:
    - name: Task trực tiếp - packages
      ansible.builtin.debug:
        msg: "packages: task trực tiếp"
      tags: [packages]

    - name: Import tĩnh - security
      ansible.builtin.import_tasks: tasks/static.yml
      tags: [security]

    - name: Include động - configure
      ansible.builtin.include_tasks:
        file: tasks/dynamic.yml
        apply:
          tags: [configure]
      tags: [configure]
```

**`roles/audit/tasks/main.yml`**

```yaml
---
- name: Audit từ role
  ansible.builtin.debug:
    msg: "audit: task trong role"
```

**`tasks/static.yml`**

```yaml
---
- name: Kiểm tra từ import tĩnh
  ansible.builtin.debug:
    msg: "security: task được thừa hưởng tag"
```

**`tasks/dynamic.yml`**

```yaml
---
- name: Cập nhật cấu hình từ include động
  ansible.builtin.debug:
    msg: "configure: task thứ nhất"

- name: Kiểm tra cấu hình từ include động
  ansible.builtin.debug:
    msg: "configure: task thứ hai"
```

Từ thư mục `tag-lab`, chạy:

```bash
# Kiểm tra cú pháp trước khi thực thi
ansible-playbook -i inventory.ini site.yml --syntax-check

# Quan sát các tag mà Ansible biết tại thời điểm phân tích
ansible-playbook -i inventory.ini site.yml --list-tags

# Chỉ chạy task trực tiếp
ansible-playbook -i inventory.ini site.yml --tags packages

# Chạy task trong import tĩnh, dù file static.yml không khai báo tags
ansible-playbook -i inventory.ini site.yml --tags security

# Chạy lệnh include động và cả hai task được gắn tag qua apply
ansible-playbook -i inventory.ini site.yml --tags configure

# Chạy role audit
ansible-playbook -i inventory.ini site.yml --tags audit
```

Kết quả dự kiến:

| Lệnh chọn | Thông báo `debug` xuất hiện |
| --- | --- |
| `--tags packages` | `packages: task trực tiếp` |
| `--tags security` | `security: task được thừa hưởng tag` |
| `--tags configure` | `configure: task thứ nhất`, `configure: task thứ hai` |
| `--tags audit` | `audit: task trong role` |
| Không truyền bộ lọc tag | Cả năm thông báo ở trên |

Để tự kiểm chứng sự khác nhau giữa import tĩnh và include động, hãy **bỏ phần `apply.tags`** khỏi câu lệnh `include_tasks` trong bản thử nghiệm rồi chạy lại `--tags configure`. Ansible vẫn chọn câu lệnh include, nhưng hai task không có tag trong `tasks/dynamic.yml` sẽ không chạy. Khôi phục `apply.tags` sau khi quan sát.

## 7. Quan sát và kiểm tra trước khi vận hành nhiều máy

Với hạ tầng thực, nên kiểm tra phạm vi tác vụ trước khi thay đổi cấu hình:

```bash
# Xem các task có thể liệt kê mà không thực thi
ansible-playbook -i inventory.ini site.yml --list-tasks --tags configure

# Xem danh sách tag nhận diện được khi phân tích playbook
ansible-playbook -i inventory.ini site.yml --list-tags

# Chạy thử chế độ check và hiển thị diff nếu module hỗ trợ
ansible-playbook -i inventory.ini site.yml --check --diff --tags configure

# Giới hạn trước trên một máy thử nghiệm trong inventory
ansible-playbook -i inventory.ini site.yml --limit app-canary --tags configure --check
```

Trong câu lệnh cuối, `app-canary` là ví dụ tên máy/nhóm máy mà **inventory thực tế phải có**; nó không xuất hiện trong inventory localhost của bài lab.

Có ba lưu ý quan trọng:

1. **`--list-tags` và `--list-tasks` không thể hiện đầy đủ mọi nội dung include động** nếu những nội dung đó chỉ được xác định khi chạy. Đặc biệt, tag và task nằm sâu trong `include_tasks` hoặc `include_role` có thể không được liệt kê trước. Hãy kiểm chứng trên môi trường thử nghiệm.
2. `--check` dự đoán thay đổi theo khả năng hỗ trợ của từng module; nó không bảo đảm mô phỏng hoàn toàn mọi tác động. `--diff` cũng chỉ hiển thị chênh lệch khi module hỗ trợ.
3. Đầu ra `--diff` có thể lộ giá trị cấu hình nhạy cảm. Khi sử dụng Ansible Vault để quản lý bí mật, vẫn phải kiểm soát log, quyền xem kết quả và dùng `no_log` ở những task phù hợp.

Tags và `--limit` giải quyết **hai chiều độc lập** của phạm vi chạy: `--tags configure` chọn **việc gì** được thực hiện, còn `--limit app-canary` chọn **máy nào** nhận các việc đó. Trong quản lý hạ tầng nhiều máy, hãy kiểm soát cả hai.

## 8. Những lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Dùng `--tags deploy`, có dòng include nhưng task con không chạy | Tag chỉ đặt trên `include_tasks` hoặc `include_role`. | Thêm tag vào task con và bảo đảm include được chọn, hoặc dùng `apply.tags` cùng tag ở include. |
| Chạy một tag nhưng nhiều task ngoài ý định cũng chạy | Tag gắn ở play, block, role hoặc import tĩnh được kế thừa. | Kiểm tra nhãn ở cấp cha, chia nhỏ block/role hoặc chọn nhãn có phạm vi hẹp hơn. |
| Task `never` vẫn chạy | Task còn mang tag khác được truyền qua `--tags`. | Kiểm tra toàn bộ tags của task và các tags được kế thừa. |
| Task kiểm tra đầu vào chạy trong mọi đợt chọn tag | Task có `always`. | Đây là hành vi có chủ đích; chỉ dùng `--skip-tags always` khi hiểu rõ tác động. |
| `--list-tasks` không thấy task trong file include | Include động chưa được mở rộng ở bước liệt kê. | Chạy thử trên localhost/canary và xem luồng thực thi thực tế. |
| Chạy riêng tag `service` làm lỗi vì chưa có gói hoặc cấu hình | Tags không tự giải quyết phụ thuộc giữa các task. | Thiết kế tiền điều kiện hoặc chọn thêm tags cần thiết; bảo đảm task có tính lặp lại an toàn. |
| `--skip-tags risky` bỏ qua cả task được chọn bằng tag khác | Tag loại trừ vẫn áp dụng nếu task có `risky`. | Rà soát giao của các tag và cách đặt nhãn. |

**Quy ước đặt tên hữu ích:** đặt tag ngắn, mô tả mục đích (`packages`, `configure`, `deploy`, `verify`), giữ cách viết nhất quán giữa các role/collection và ghi rõ các tag được hỗ trợ trong tài liệu vận hành. Tránh dùng tags làm cơ chế phân nhánh nghiệp vụ phức tạp; khi logic cần điều kiện, hãy dùng `when`, biến, role hoặc playbook được tổ chức phù hợp.

## 9. Tự kiểm tra kiến thức

**Tình huống 1.** Một play có `tags: [web]`; bên trong có task A `tags: [configure]` và task B không khai báo tag. Khi chạy `--tags web`, task nào được chọn?

> **Đáp án:** Cả A và B, vì mọi task trong play kế thừa `web`.

**Tình huống 2.** Một `import_tasks: tasks/db.yml` được gắn `tags: [database]`, còn các task trong `db.yml` không khai báo tag. `--tags database` có chạy các task đó không?

> **Đáp án:** Có. `import_tasks` là import tĩnh nên tag được kế thừa vào các task nhập.

**Tình huống 3.** Thay `import_tasks` bằng `include_tasks` và giữ nguyên tag ở include. `--tags database` có chắc chạy các task không có tag bên trong không?

> **Đáp án:** Không. Với include động, tag chỉ gắn trên lệnh include. Cần `apply.tags` hoặc tag trên các task con và một cách để câu lệnh include được chọn.

**Tình huống 4.** Task có `tags: [never, backup]`. Chạy bình thường không truyền `--tags` thì sao? Chạy `--tags backup` thì sao?

> **Đáp án:** Chạy bình thường task bị bỏ qua; `--tags backup` chủ động chọn task này.

**Tình huống 5.** Bạn có 100 máy chủ, nhưng chỉ muốn thử phần `configure` trên máy canary trước. Phải chọn những chiều phạm vi nào?

> **Đáp án:** Kết hợp `--tags configure` để chọn task với `--limit <tên-canary>` để chọn host; dùng thêm `--check --diff` nếu các module hỗ trợ và đầu ra không làm lộ bí mật.

## 10. Ghi nhớ khi thiết kế playbook tái sử dụng

- **Task, play, block, role trong `roles:` và import tĩnh:** tag ở cấp chứa có thể được kế thừa xuống task.
- **Include động:** tag đặt ở include chỉ chọn câu lệnh nạp; muốn chọn task con phải dùng tag nội bộ hoặc `apply`.
- **`always` và `never`:** là hai trường hợp đặc biệt; cần hiểu trước khi kết hợp với `--tags`/`--skip-tags`.
- **Bản chạy an toàn:** kiểm tra cú pháp, phạm vi tag, giới hạn máy đích và dùng môi trường canary trước khi triển khai đồng loạt.

Đọc thêm: [Ansible — Tags](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_tags.html), [Reusing Ansible artifacts](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse.html).
