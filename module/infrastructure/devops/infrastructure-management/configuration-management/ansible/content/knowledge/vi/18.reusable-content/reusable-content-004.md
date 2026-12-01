# Ghép playbook bằng `import_playbook` trong Ansible

## 1. Vì sao cần ghép nhiều playbook?

Khi quản lý hạ tầng bằng Ansible, một quy trình thường gồm nhiều giai đoạn: kiểm tra điều kiện ban đầu, chuẩn bị hệ điều hành, cấu hình dịch vụ, triển khai ứng dụng và xác minh kết quả. Dồn tất cả vào một file `site.yml` khiến playbook dài, khó xem lại và khó tái sử dụng giữa các môi trường. Ngược lại, chạy thủ công từng file riêng lẻ dễ sai thứ tự hoặc bỏ sót bước.

`ansible.builtin.import_playbook` cho phép tạo **playbook điều phối** (entry point) bằng cách ghép các playbook nhỏ theo thứ tự khai báo. Mỗi playbook con vẫn tự khai báo các *play* của mình, bao gồm `hosts`, `become`, `vars`, `tasks` và `roles` khi cần. Đây là cách tái sử dụng ở **cấp playbook**, phù hợp với việc tổ chức một quy trình vận hành trên nhiều nhóm máy.

Sau bài này, bạn có thể:

- Viết playbook chính để gọi tuần tự nhiều playbook con.
- Phân biệt import tĩnh ở cấp playbook với import/include ở cấp task.
- Truyền biến, gắn tag và kiểm soát inventory khi chạy playbook đã ghép.
- Kiểm tra cấu trúc, xem trước phạm vi thay đổi và xử lý những lỗi import thường gặp.

> **Nguyên tắc cốt lõi:** `import_playbook` được Ansible xử lý **khi phân tích playbook, trước khi chạy các task**. Nó phải nằm ở **cấp cao nhất** của danh sách play, không nằm trong `tasks`, `handlers` hoặc `block` của một play.

## 2. Cú pháp và vị trí hợp lệ

Cú pháp nên dùng là tên đầy đủ của hành động (FQCN) `ansible.builtin.import_playbook`:

```yaml
# site.yml
---
- name: Chuẩn bị máy chủ
  ansible.builtin.import_playbook: prepare.yml

- name: Cấu hình dịch vụ
  ansible.builtin.import_playbook: configure.yml

- name: Xác minh cấu hình
  ansible.builtin.import_playbook: verify.yml
```

Ansible đọc `site.yml`, nạp nội dung của `prepare.yml`, `configure.yml`, `verify.yml` vào kế hoạch thực thi rồi chạy các play theo thứ tự đó. Một playbook con có thể chứa một hoặc nhiều play. Nếu `prepare.yml` có hai play, cả hai play này được thực hiện trước khi chuyển đến các play của `configure.yml`.

File được import là **playbook hoàn chỉnh**, tức có danh sách play ở cấp gốc:

```yaml
# prepare.yml
---
- name: Kiểm tra kết nối tới nhóm application
  hosts: app
  gather_facts: false

  tasks:
    - name: Kiểm tra Ansible có thể thực thi tác vụ
      ansible.builtin.ping:
```

Không đặt `import_playbook` bên trong một play:

```yaml
# SAI: import_playbook không phải task
---
- name: Cấu hình nhóm app
  hosts: app
  tasks:
    - name: Ghép một playbook ở cấp task
      ansible.builtin.import_playbook: configure.yml
```

Nếu cần tái sử dụng **các task** trong `tasks:`, dùng `ansible.builtin.import_tasks` (tĩnh) hoặc `ansible.builtin.include_tasks` (động). Nếu cần tái sử dụng một **role**, dùng `ansible.builtin.import_role` hoặc `ansible.builtin.include_role`. Không có `include_playbook` động tương ứng với `import_playbook`.

## 3. Ví dụ hoàn chỉnh: chuẩn bị → triển khai → kiểm chứng

Ví dụ này giả lập một lần triển khai phiên bản ứng dụng. Nó sử dụng `localhost` để bạn luyện tập không cần máy chủ thật; `set_fact` chỉ lưu giá trị trong phiên chạy, **không cài đặt hay thay đổi dịch vụ**. Trong hệ thống thực, có thể thay bước mô phỏng bằng role cài đặt, template cấu hình và kiểm tra health check.

### 3.1. Cấu trúc thư mục

```text
ansible-demo/
├── inventory.ini
├── site.yml
├── 10_prepare.yml
├── 20_deploy.yml
└── 30_verify.yml
```

`inventory.ini`:

```ini
[app]
localhost ansible_connection=local
```

`site.yml` là entry point mà người vận hành hoặc pipeline CI/CD gọi:

```yaml
---
- name: Giai đoạn 1 - Chuẩn bị
  ansible.builtin.import_playbook: 10_prepare.yml

- name: Giai đoạn 2 - Triển khai phiên bản
  ansible.builtin.import_playbook: 20_deploy.yml
  vars:
    demo_release: "v1.2.3"

- name: Giai đoạn 3 - Xác minh phiên bản
  ansible.builtin.import_playbook: 30_verify.yml
  vars:
    expected_release: "v1.2.3"
```

Các file được tham chiếu bằng đường dẫn tương đối từ playbook đang chứa lệnh import. Với cấu trúc trên, mọi file cùng cấp với `site.yml`.

### 3.2. Playbook chuẩn bị

`10_prepare.yml`:

```yaml
---
- name: Kiểm tra môi trường trước triển khai
  hosts: app
  gather_facts: false

  tasks:
    - name: Xác nhận máy đích nằm trong nhóm app
      ansible.builtin.assert:
        that:
          - inventory_hostname in groups['app']
        fail_msg: "Máy đích chưa được khai báo trong nhóm app"

    - name: Thông báo bắt đầu quy trình
      ansible.builtin.debug:
        msg: "Bắt đầu triển khai trên {{ inventory_hostname }}"
```

Trong dự án thật, bước chuẩn bị có thể kiểm tra hệ điều hành, dung lượng đĩa, kết nối tới kho gói hoặc các biến bắt buộc. Hãy dùng các kiểm tra cụ thể phù hợp với môi trường thay vì chỉ in thông báo.

### 3.3. Playbook triển khai

`20_deploy.yml`:

```yaml
---
- name: Ghi nhận phiên bản triển khai giả lập
  hosts: app
  gather_facts: false

  tasks:
    - name: Kiểm tra biến phiên bản được truyền vào
      ansible.builtin.assert:
        that:
          - demo_release is defined
          - demo_release | default('') | length > 0
        fail_msg: "Cần truyền biến demo_release"

    - name: Mô phỏng kết quả triển khai của từng host
      ansible.builtin.set_fact:
        deployed_release: "{{ demo_release }}"

    - name: Hiển thị phiên bản đã ghi nhận
      ansible.builtin.debug:
        msg: "Đã ghi nhận {{ deployed_release }} trên {{ inventory_hostname }}"
```

Biến `demo_release` nhận giá trị từ `vars` tại lệnh import trong `site.yml`. `set_fact` tạo biến gắn với host. Trong cùng lần chạy `site.yml`, play tiếp theo trên host đó có thể đọc lại biến này. Không dựa vào `set_fact` để lưu trạng thái giữa những lần chạy độc lập nếu chưa chủ động cấu hình cơ chế lưu fact.

### 3.4. Playbook xác minh

`30_verify.yml`:

```yaml
---
- name: Xác minh phiên bản sau triển khai giả lập
  hosts: app
  gather_facts: false

  tasks:
    - name: Đối chiếu phiên bản đã triển khai với kỳ vọng
      ansible.builtin.assert:
        that:
          - deployed_release | default('') == expected_release
        success_msg: "Phiên bản khớp: {{ expected_release }}"
        fail_msg: "Chưa triển khai đúng phiên bản {{ expected_release }}"
```

Chạy toàn bộ quy trình từ thư mục `ansible-demo`:

```bash
ansible-playbook -i inventory.ini site.yml
```

Khi mọi bước thành công, Ansible lần lượt hiển thị các play *Kiểm tra môi trường*, *Ghi nhận phiên bản* và *Xác minh phiên bản*. `assert` cuối cùng thành công vì `deployed_release` bằng `v1.2.3`. Nếu bỏ giai đoạn triển khai hoặc đổi `expected_release` thành một giá trị khác, bước xác minh sẽ báo lỗi; đó là hành vi có chủ đích của ví dụ.

### 3.5. Hình dung thứ tự thực thi

```mermaid
flowchart TD
    A["site.yml: điểm vào"] --> B["Import 10_prepare.yml"]
    B --> C["Play: kiểm tra app"]
    C --> D["Import 20_deploy.yml"]
    D --> E["Play: ghi nhận deployed_release"]
    E --> F["Import 30_verify.yml"]
    F --> G["Play: so sánh với expected_release"]
```

Các hộp **Import** mô tả cấu trúc đã được Ansible ghép trước khi thực thi; chúng không phải những task chạy trên host từ xa. Thứ tự của các *play* được bảo toàn, nhưng trong một play, Ansible vẫn có thể thực hiện task trên nhiều host theo chiến lược và số lượng fork được cấu hình.

## 4. Hiểu đúng phạm vi cấu hình khi ghép playbook

| Thành phần | Đặt ở đâu? | Ý nghĩa |
| --- | --- | --- |
| `ansible.builtin.import_playbook` | Danh sách cấp gốc trong `site.yml` hoặc một playbook khác | Xác định file playbook sẽ được ghép tĩnh và thứ tự ghép. |
| `hosts` | Trong từng play của playbook con | Quyết định nhóm máy nhận task của play đó. |
| `gather_facts`, `become`, `serial`, `strategy` | Trong từng play | Điều khiển hành vi thực thi tương ứng với play ấy. |
| `tasks`, `roles`, `handlers` | Trong từng play | Mô tả công việc thực hiện trên host. |
| `vars` tại lệnh import | Cùng cấp với `ansible.builtin.import_playbook` | Truyền biến cho các play được import. |
| `tags` tại lệnh import | Cùng cấp với `ansible.builtin.import_playbook` | Gắn tag được kế thừa cho các task được import. |

**Ví dụ nhiều nhóm máy:**

```yaml
# site.yml
---
- ansible.builtin.import_playbook: database.yml
- ansible.builtin.import_playbook: application.yml
- ansible.builtin.import_playbook: smoke_test.yml
```

`database.yml` có thể định nghĩa `hosts: db`, `application.yml` định nghĩa `hosts: app`, còn `smoke_test.yml` chạy từ một host kiểm thử hoặc từ controller. File `site.yml` không cần (và không nên cố gán) một `hosts` chung cho cả ba playbook; phạm vi máy đích thuộc về từng play.

Một host lỗi hoặc không thể kết nối có thể bị loại khỏi các task/play tiếp theo theo cơ chế xử lý lỗi của Ansible. `import_playbook` chỉ ghép thứ tự, **không tự tạo giao dịch nguyên tử, rollback, cơ chế chờ ứng dụng sẵn sàng hay chính sách tiếp tục khi lỗi**. Các yêu cầu đó cần được thiết kế bằng task/role phù hợp (`assert`, `wait_for`, `block`/`rescue`, health check, v.v.).

## 5. Truyền biến và chọn file được import

### 5.1. Truyền biến qua `vars`

```yaml
---
- name: Cài đặt ứng dụng staging
  ansible.builtin.import_playbook: deploy.yml
  vars:
    target_environment: staging
    release_version: "2026.12.1"

- name: Cài đặt ứng dụng production
  ansible.builtin.import_playbook: deploy.yml
  vars:
    target_environment: production
    release_version: "2026.12.1"
```

Trong `deploy.yml`, các task của play có thể truy cập `{{ target_environment }}` và `{{ release_version }}`. Hãy kiểm tra `hosts`, điều kiện và idempotency trước khi áp dụng mẫu này lên hai môi trường thật: import hai lần đồng nghĩa Ansible có hai lượt play để thực thi, không phải chuyển đổi môi trường tự động. Có thể đặt biến trong inventory, `group_vars`, `host_vars` hoặc truyền `-e`; khi kết hợp nhiều nguồn biến phải tính đến **thứ tự ưu tiên biến** của Ansible.

### 5.2. Dùng Jinja2 trong đường dẫn import

Đường dẫn import có thể chứa biến **đã biết trong lúc Ansible phân tích playbook**:

```yaml
---
- name: Chọn playbook kiểm tra theo tham số đầu vào
  ansible.builtin.import_playbook: "{{ verification_playbook }}"
```

```bash
ansible-playbook -i inventory.ini entry.yml \
  -e verification_playbook=verify_linux.yml
```

Có thể đặt biến dùng cho đường dẫn trong `vars` của chính lệnh import. Điểm quyết định là biến đó phải sẵn sàng **trước khi bất kỳ task nào bắt đầu chạy**. Không thể tạo tên file import bằng `register`, `set_fact` hoặc fact mới thu thập từ host trong một task trước đó rồi mong `import_playbook` đổi file theo kết quả runtime. Biến inventory theo từng host cũng không thích hợp để chọn file cho import tĩnh.

Trong pipeline, nên giới hạn tên file được phép chọn (hoặc ánh xạ một lựa chọn như `linux`/`windows` sang đường dẫn cố định) để tránh import nhầm playbook ngoài quy trình đã phê duyệt.

### 5.3. Điều kiện `when` không biến import thành động

Ansible có hỗ trợ `when` trên câu lệnh import. Điều kiện đó được **kế thừa bởi các task trong nội dung import**; thao tác import vẫn được phân tích tĩnh. Vì vậy `when: false` không cho phép bỏ qua một file bị thiếu hoặc một lỗi cú pháp bên trong playbook con.

Nếu cần lựa chọn các nhánh công việc dựa trên kết quả runtime của từng host, tổ chức nhánh ở **cấp task** bằng `include_tasks`/`include_role`, hoặc diễn đạt điều kiện trên các task/play thực tế. Đừng đặt kỳ vọng rằng một lệnh `import_playbook` có thể chạy trong `loop` để chọn nhiều file tại thời điểm thực thi.

## 6. Tags, giới hạn host và quan sát kế hoạch chạy

Gắn tag ở dòng import để phân loại các giai đoạn:

```yaml
---
- name: Chuẩn bị
  ansible.builtin.import_playbook: 10_prepare.yml
  tags:
    - prepare

- name: Triển khai
  ansible.builtin.import_playbook: 20_deploy.yml
  vars:
    demo_release: "v1.2.3"
  tags:
    - deploy

- name: Kiểm thử
  ansible.builtin.import_playbook: 30_verify.yml
  vars:
    expected_release: "v1.2.3"
  tags:
    - verify
```

Lệnh lọc tag:

```bash
ansible-playbook -i inventory.ini site.yml --tags prepare
ansible-playbook -i inventory.ini site.yml --skip-tags verify
```

Tag đặt ở lệnh import được truyền vào các task của playbook con; task có thể mang thêm tag riêng. **Chú ý phụ thuộc giữa các giai đoạn:** với ví dụ `set_fact` ở phần 3, chạy riêng `--tags verify` sẽ thiếu `deployed_release` và bước kiểm tra thất bại. Trong ứng dụng thật, bước verify nên kiểm tra trạng thái thực tế trên máy, để có thể chạy độc lập khi cần.

Các lệnh kiểm tra hữu ích trước khi áp dụng lên hạ tầng:

```bash
# Kiểm tra cú pháp của playbook chính và những file được import.
ansible-playbook -i inventory.ini site.yml --syntax-check

# Liệt kê host mà từng play sẽ nhắm tới.
ansible-playbook -i inventory.ini site.yml --list-hosts

# Xem các task và tag sau khi mở rộng import tĩnh.
ansible-playbook -i inventory.ini site.yml --list-tasks
ansible-playbook -i inventory.ini site.yml --list-tags

# Kiểm tra thay đổi dự kiến; diff hữu ích với module hỗ trợ.
ansible-playbook -i inventory.ini site.yml --check --diff

# Chỉ thực thi trên nhóm host được chọn (vẫn phụ thuộc hosts của từng play).
ansible-playbook -i inventory.ini site.yml --limit app
```

`--syntax-check` xác minh cú pháp và các import có thể phân giải, **không xác nhận** rằng tác vụ sẽ chạy thành công trên từng host. `--check` cũng chỉ mô phỏng theo mức hỗ trợ của từng module; không phải mọi module đều dự đoán thay đổi đầy đủ. Với thay đổi quan trọng, cần kết hợp các lệnh trên với kiểm tra inventory, secret, quyền truy cập và môi trường thử nghiệm.

## 7. So sánh các cơ chế tái sử dụng trong Ansible

| Cơ chế | Mức sử dụng | Khi được xử lý | Trường hợp phù hợp |
| --- | --- | --- | --- |
| `import_playbook` | Top-level của playbook | Tĩnh, khi phân tích | Ghép nhiều play có thể phục vụ các nhóm host khác nhau. |
| `import_tasks` | Trong `tasks`/cấu trúc task tương ứng | Tĩnh, khi phân tích | Tách nhóm task có cấu trúc xác định. |
| `include_tasks` | Trong `tasks` | Động, lúc chạy | Chọn file task theo biến runtime, hoặc lặp qua các nhóm task. |
| `import_role` | Trong `tasks` | Tĩnh, khi phân tích | Dùng role với cấu trúc cố định, thuận lợi cho việc xem trước task. |
| `include_role` | Trong `tasks` | Động, lúc chạy | Nạp role có điều kiện hoặc theo vòng lặp. |
| `roles:` | Thuộc một play | Tĩnh | Khai báo các role chính theo thứ tự của play. |

Ví dụ bạn có `site.yml` cần cấu hình database rồi ứng dụng: `import_playbook` là lựa chọn tự nhiên. Nếu `configure.yml` cần chọn cách cài đặt theo hệ điều hành đã được phát hiện ở runtime, `include_tasks` có thể phù hợp hơn **bên trong** `configure.yml`:

```yaml
# Một play nằm trong configure.yml
---
- name: Chọn nhóm task theo họ hệ điều hành
  hosts: app
  gather_facts: true

  tasks:
    - name: Nạp task cấu hình cho họ hệ điều hành đã biết
      ansible.builtin.include_tasks: "tasks/{{ ansible_facts['os_family'] | lower }}.yml"
```

Với mô hình này, `site.yml` vẫn có thể import tĩnh `configure.yml`, còn task trong playbook con được nạp động theo fact của host. Các file `tasks/*.yml` trong ví dụ phải tồn tại, chứa **danh sách task** và được đặt tên đúng với giá trị `os_family` dự kiến.

## 8. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Ansible báo không thể dùng `import_playbook` như một task | Đặt lệnh import dưới `tasks:` hoặc `block:`. | Đưa lệnh import về danh sách cấp gốc; hoặc đổi sang `import_tasks`/`include_tasks` nếu file chứa task. |
| Không tìm thấy file import | Sai tên, sai phần mở rộng, sai đường dẫn tương đối. | Kiểm tra vị trí file so với playbook chứa import và chạy `--syntax-check`. |
| File con bị báo lỗi cấu trúc playbook | File chỉ chứa các task mà không có `hosts` và play. | Bọc thành một play hợp lệ hoặc import bằng cơ chế task phù hợp. |
| Biến dùng trong tên file import chưa xác định | Biến chỉ được tạo trong task chạy sau, hoặc lấy từ fact runtime. | Cung cấp biến ở thời điểm phân tích qua `vars` hoặc `--extra-vars`, hoặc chuyển lựa chọn động xuống cấp task. |
| Chạy `--tags verify` khiến phép kiểm tra thiếu dữ liệu | Bước xác minh phụ thuộc vào fact/biến do giai đoạn bị lọc tạo ra. | Thiết kế verify đọc trạng thái thực tế hoặc giữ các task phụ thuộc trong cùng lần chạy. |
| Một số host không đi tới play kế tiếp | `hosts` khác nhau, host bị giới hạn bởi `--limit`, hoặc đã lỗi/unreachable. | Xem `--list-hosts`, recap và log của từng play; sửa inventory hoặc điều kiện thất bại. |
| Mong `when` bỏ qua file không tồn tại | Nhầm điều kiện chạy task với quá trình phân tích import tĩnh. | Bảo đảm file import tồn tại; chỉ sử dụng `when` để kiểm soát công việc được thực thi. |
| Quy trình khó bảo trì vì import lồng quá sâu | Chuỗi import phân tán, tên file khó theo dõi, rủi ro vòng tham chiếu. | Giữ entry point rõ ràng, tránh import vòng; chuyển nhóm công việc lặp lại thành role. |

## 9. Gợi ý tổ chức playbook trong môi trường nhiều máy

Khi bài thực hành được mở rộng thành hệ thống thật, có thể bố trí:

```text
infra-ansible/
├── inventories/
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all.yml
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
│           └── all.yml
├── playbooks/
│   ├── site.yml
│   ├── prepare.yml
│   ├── configure_database.yml
│   ├── configure_app.yml
│   └── verify.yml
└── roles/
    ├── common/
    ├── database/
    └── app/
```

`playbooks/site.yml`:

```yaml
---
- ansible.builtin.import_playbook: prepare.yml
- ansible.builtin.import_playbook: configure_database.yml
- ansible.builtin.import_playbook: configure_app.yml
- ansible.builtin.import_playbook: verify.yml
```

Lệnh chạy cho staging có thể là:

```bash
ansible-playbook -i inventories/staging/hosts.yml playbooks/site.yml \
  --syntax-check
ansible-playbook -i inventories/staging/hosts.yml playbooks/site.yml \
  --check --diff
```

Sau khi đã kiểm tra và được phép áp dụng thay đổi, chạy lại playbook không có `--check`. Với production, thay inventory và cấu hình đầu vào tương ứng. `import_playbook` không tự xác định staging hay production; **inventory và biến đầu vào** mới quyết định máy và cấu hình nào được nhắm tới.

Một số thực hành tốt:

1. Dùng `site.yml` ngắn làm bản đồ quy trình; đặt công việc chi tiết trong playbook con và role.
2. Đặt tên file theo chức năng, hoặc thêm tiền tố thứ tự khi giai đoạn thực sự cần thứ tự cố định.
3. Khai báo `hosts` rõ ràng trong từng play; tránh phụ thuộc vào việc người chạy nhớ chọn nhóm máy nào.
4. Làm các tác vụ cấu hình có tính **idempotent**, để chạy lại không tạo thay đổi không cần thiết.
5. Giữ password/token trong Ansible Vault hoặc hệ thống quản lý secret phù hợp; không ghi thẳng vào các playbook có thể commit.
6. Chạy `--syntax-check`, `--list-hosts`, `--list-tasks` và kiểm tra trên môi trường thử nghiệm trước khi chạy diện rộng; dùng `--limit`, `serial` hoặc chính sách rollout phù hợp để giảm phạm vi tác động.

## 10. Bài tập thực hành

**Bài tập A — Thêm một playbook kiểm tra trước.** Tạo `05_preflight.yml` với `hosts: app`, `gather_facts: false` và task `ansible.builtin.assert` xác nhận `required_release` đã được định nghĩa. Import file này trước `10_prepare.yml`; truyền `required_release` từ `vars` tại import. Dùng `--list-tasks` để xác nhận task xuất hiện đầu tiên.

**Bài tập B — Kiểm tra tác động của tags.** Thêm `tags: [deploy]` vào import `20_deploy.yml`, chạy `--list-tags` rồi thử `--tags deploy`. Quan sát bước nào chạy, bước nào bị bỏ qua. Giải thích vì sao `30_verify.yml` không thể phụ thuộc vào một biến do task bị lọc tạo ra.

**Bài tập C — Chọn file bằng biến trước khi chạy.** Tạo hai playbook `verify_fast.yml` và `verify_full.yml`, mỗi file có một play và một task `debug` khác nhau. Viết `site.yml` import `"{{ verification_playbook }}"`, rồi chạy hai lần với các giá trị `-e verification_playbook=...`. Thử dùng `set_fact` để tạo biến này trong một play trước import và giải thích lý do cách đó không dùng được cho việc chọn file tĩnh.

**Câu hỏi tự kiểm tra:**

1. Tại sao `import_playbook` không được đặt trong `tasks:`?
2. Nếu file con có `hosts: db`, còn playbook được import trước đó có `hosts: app`, task trong file con chạy trên nhóm nào?
3. Sự khác biệt giữa `import_playbook` và `include_tasks` về thời điểm nạp file là gì?
4. Vì sao `--syntax-check` và `--check --diff` đều hữu ích nhưng không thay thế được việc thử nghiệm trên máy thật?

## Tài liệu tham khảo

- [Ansible Community Documentation — `ansible.builtin.import_playbook`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/import_playbook_module.html): cú pháp, vị trí hợp lệ và ví dụ.
- [Ansible Community Documentation — Reusing Ansible artifacts](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse.html): phân biệt import tĩnh và include động.
- [Ansible Community Documentation — Conditionals](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_conditionals.html): điều kiện khi tái sử dụng nội dung.
- [Ansible Community Documentation — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): nguồn và cách truyền biến.

**Ghi nhớ:** `import_playbook` là công cụ ghép **các playbook hoàn chỉnh** ở cấp gốc thành một quy trình có thứ tự và có thể xem trước. Hãy giữ từng play tự mô tả host, điều kiện và công việc; dùng role hoặc các cơ chế tái sử dụng task cho phần logic nằm bên trong play.
