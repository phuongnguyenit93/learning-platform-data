# Quản lý thay đổi cấu hình qua Git và rà soát pull request

Khi Ansible quản lý hàng chục hoặc hàng trăm máy, một dòng chỉnh sửa trong inventory, biến, template hoặc role có thể làm thay đổi cấu hình của cả một nhóm máy. Nếu sửa trực tiếp trên máy điều khiển rồi chạy ngay lên production, nhóm vận hành khó trả lời những câu hỏi cơ bản: **ai đã thay đổi, vì sao thay đổi, tác động tới máy nào, ai đã xem xét và có thể khôi phục trạng thái trước đó bằng cách nào?**

Git và quy trình **pull request (PR)** giúp lưu lại lịch sử, thảo luận tác động, kiểm tra tự động và yêu cầu người có trách nhiệm phê duyệt trước khi đưa một phiên bản cấu hình mới vào nhánh chuẩn. Trong chương **Quản lý môi trường** của lộ trình tự động hóa cấu hình hạ tầng với Ansible, bài học này kết nối inventory, playbook, roles, collections, biến Jinja2, Vault và các kỹ thuật kiểm tra trước khi áp dụng thay đổi.

Trọng tâm là xem **mã nguồn Ansible như mô tả trạng thái mong muốn**, tổ chức thay đổi nhỏ, có kiểm chứng, và dùng PR làm điểm kiểm soát trước khi triển khai nhất quán trên nhiều máy.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Mô tả vai trò khác nhau của **Git**, **pull request**, **CI** và **Ansible runtime** trong quản lý cấu hình.
- Tổ chức playbook, role, inventory, biến cho các môi trường khác nhau mà vẫn tái sử dụng logic.
- Tạo branch, commit một thay đổi có phạm vi rõ ràng, tạo PR và chuẩn bị thông tin để người khác rà soát.
- Chọn các bước kiểm tra phù hợp: `git diff --check`, `ansible-lint`, `--syntax-check`, `--check --diff` và chạy thử trong staging.
- Rà soát tác động tới inventory, biến, handlers, dịch vụ, secrets, quyền truy cập và khả năng quay lại phiên bản trước.
- Phân biệt **hoàn nguyên thay đổi trong Git** với **khôi phục cấu hình thực tế trên máy đích**.

## 2. Git nằm ở đâu trong quy trình vận hành Ansible?

Một quy trình phổ biến:

```mermaid
flowchart LR
    A["Người viết sửa Ansible<br/>trên feature branch"] --> B["Commit và mở PR"]
    B --> C["CI kiểm tra tĩnh<br/>lint / syntax"]
    C --> D["Kiểm tra tác động<br/>check mode / staging"]
    D --> E["Review và phê duyệt"]
    E --> F["Merge vào nhánh chuẩn"]
    F --> G["Pipeline được ủy quyền<br/>chạy Ansible"]
    G --> H["Máy đích đạt<br/>cấu hình mong muốn"]
    H --> I["Giám sát và phát hiện drift"]
    I --> A
```

Trong mô hình này:

| Thành phần | Trách nhiệm | Giới hạn |
| --- | --- | --- |
| **Git repository** | Lưu mã nguồn, lịch sử thay đổi và phiên bản mong muốn | Không tự biết trạng thái thật của máy đích |
| **Branch + commit** | Đóng gói một thay đổi có thể đối chiếu và truy vết | Một commit hợp lệ vẫn có thể chứa lỗi logic |
| **Pull request** | Thảo luận, kiểm tra và phê duyệt trước merge | Review không thay thế thử nghiệm trên môi trường phù hợp |
| **CI checks** | Lint, kiểm tra cú pháp, chính sách, test trong môi trường được chuẩn bị | Không nhất thiết có quyền hoặc điều kiện giống production |
| **Ansible execution** | Đọc inventory, variables, playbook và thực sự áp dụng trạng thái lên máy | Có thể thất bại giữa chừng, phụ thuộc kết nối và trạng thái hiện tại |
| **Giám sát/drift detection** | Phát hiện khi cấu hình thực tế khác trạng thái mong muốn | Cần quy trình ghi nhận, sửa drift và tái áp dụng an toàn |

**Điểm phân biệt then chốt:** merge một PR chỉ thay đổi phiên bản nội dung trong Git. **Cấu hình trên máy chỉ thay đổi khi một quá trình triển khai phù hợp chạy Ansible** (hoặc công cụ khác tiêu thụ cấu hình). Không mặc định cho rằng merge đã đồng nghĩa với deploy thành công.

## 3. Tổ chức repository để tách môi trường, tái sử dụng logic

Một cấu trúc project đơn giản:

```text
ansible-infra/
├── ansible.cfg
├── requirements.yml
├── inventories/
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── app.yml
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
│           └── app.yml
├── playbooks/
│   └── site.yml
├── roles/
│   └── app_config/
│       ├── defaults/main.yml
│       ├── tasks/main.yml
│       └── templates/app.ini.j2
└── .github/
    └── CODEOWNERS
```

Đây là cấu trúc **minh họa**, không phải khuôn mẫu bắt buộc của Ansible. Có thể dùng dynamic inventory, collections hoặc một repository riêng cho mỗi môi trường tùy quy mô và chính sách tổ chức.

Vì `playbooks/site.yml` nằm trong thư mục con còn `roles/` ở thư mục gốc repository, cấu hình `ansible.cfg` tại gốc project để Ansible tìm đúng role khi chạy các lệnh ví dụ từ thư mục gốc:

```ini
[defaults]
roles_path = ./roles
```

Khi thực hành, hãy chạy các lệnh `ansible-playbook` trong thư mục `ansible-infra/` để sử dụng đúng `ansible.cfg` của project. Đường dẫn tương đối và vị trí file cấu hình sẽ ảnh hưởng tới việc phân giải roles.

Ý tưởng thiết kế:

- **Playbook và role** mô tả *cách* cấu hình ứng dụng.
- **Inventory** xác định *máy nào* thuộc staging và production.
- **`group_vars`, `host_vars`, role defaults** mô tả các giá trị thay đổi theo nhóm máy hoặc môi trường.
- **`requirements.yml`** ghi các phụ thuộc role/collection cần có khi tái dựng môi trường chạy.
- **Git và PR** là nơi xem xét những thay đổi trong các nguồn đầu vào này.

Nhờ tách biệt, cùng một role có thể triển khai đến hai môi trường với giá trị khác nhau, giảm nguy cơ sao chép hai phiên bản playbook rồi để chúng lệch nhau theo thời gian.

### Ví dụ inventory và biến theo môi trường

`inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    app:
      hosts:
        staging-app-01:
          ansible_host: 192.0.2.10
```

`inventories/staging/group_vars/app.yml`:

```yaml
---
app_port: 8080
app_config_path: /etc/example-app/app.ini
```

`inventories/production/hosts.yml`:

```yaml
---
all:
  children:
    app:
      hosts:
        prod-app-01:
          ansible_host: 192.0.2.20
```

`inventories/production/group_vars/app.yml`:

```yaml
---
app_port: 8080
app_config_path: /etc/example-app/app.ini
```

Địa chỉ `192.0.2.x` thuộc dải địa chỉ dành cho tài liệu, **không phải địa chỉ máy thật có thể kết nối**. Khi áp dụng, thay bằng inventory thực tế và đúng phương thức kết nối.

Role dùng biến đó:

`roles/app_config/tasks/main.yml`:

```yaml
---
- name: Kiểm tra cổng ứng dụng hợp lệ
  ansible.builtin.assert:
    that:
      - app_port | int > 0
      - app_port | int <= 65535
    fail_msg: "app_port phải thuộc khoảng 1 đến 65535"

- name: Ghi cấu hình ứng dụng
  ansible.builtin.template:
    src: app.ini.j2
    dest: "{{ app_config_path }}"
    owner: root
    group: root
    mode: "0644"
```

`roles/app_config/templates/app.ini.j2`:

```ini
[server]
listen_port={{ app_port }}
```

`playbooks/site.yml`:

```yaml
---
- name: Áp dụng cấu hình ứng dụng
  hosts: app
  become: true
  gather_facts: false
  roles:
    - app_config
```

Trong môi trường thật, cần bổ sung logic khởi động lại/reload dịch vụ khi file đổi, kiểm tra dịch vụ sau cập nhật và xử lý rollback. Các ví dụ trên tập trung vào phần **đầu vào cấu hình được quản lý bằng Git**.

## 4. Một thay đổi cụ thể: đổi cổng ứng dụng ở staging

Giả sử nhóm cần kiểm thử ứng dụng ở cổng `8081` trong staging, còn production vẫn sử dụng `8080`. Phạm vi đúng của thay đổi có thể chỉ là:

```diff
--- a/inventories/staging/group_vars/app.yml
+++ b/inventories/staging/group_vars/app.yml
@@
-app_port: 8080
+app_port: 8081
 app_config_path: /etc/example-app/app.ini
```

Điều cần ghi nhận trong PR:

1. **Lý do** đổi cổng là gì? Ví dụ tránh xung đột với dịch vụ hiện hữu trong giai đoạn kiểm thử.
2. **Máy bị ảnh hưởng** là nhóm `app` thuộc inventory staging, không phải production — với điều kiện pipeline dùng đúng inventory và biến.
3. **Phụ thuộc** có thể gồm load balancer, firewall, health check, monitoring và ứng dụng gọi tới cổng này.
4. **Đánh giá tác động**: role render file cấu hình ra sao, dịch vụ có cần restart không, thời gian gián đoạn có chấp nhận được không?
5. **Xác minh và phục hồi**: kế hoạch thử nghiệm trước/sau và cách trở về `8080` nếu yêu cầu không đạt.

Một PR chỉ đổi một dòng vẫn có thể gây lỗi nghiêm trọng nếu biến được dùng ở nhiều nơi. Vì vậy review cần dựa vào **đường đi của biến qua inventory → playbook → role/template → dịch vụ**, không chỉ dựa vào số dòng thay đổi.

## 5. Quy trình Git từ branch đến pull request

Các lệnh sau minh họa thao tác trong một repository đã thiết lập `origin` và nhánh chuẩn `main`. Chúng dành cho người học thực hành trên bản sao project của mình; không chạy thay đổi cấu hình máy đích.

### Bước 1 — Đồng bộ nhánh chuẩn và tạo feature branch

```bash
git switch main
git pull --ff-only origin main
git switch -c change/staging-app-port-8081
```

Tên branch giúp người xem đoán chủ đề; có thể dùng cách đặt tên theo issue, ví dụ `infra/1234-staging-port`. Không đưa bí mật hoặc thông tin nhạy cảm vào tên branch.

### Bước 2 — Sửa tập file có phạm vi nhỏ

Sửa `inventories/staging/group_vars/app.yml` để cập nhật `app_port`. Sau đó kiểm tra:

```bash
git status --short
git diff --check
git diff -- inventories/staging/group_vars/app.yml
```

- `git status --short` cho biết file nào đang thay đổi.
- `git diff --check` phát hiện một số lỗi khoảng trắng và conflict marker trong nội dung thay đổi.
- `git diff` hiển thị chính xác những dòng bị đổi; cũng cần kiểm tra **file ngoài phạm vi dự kiến**.

**Không đưa file mật khẩu Vault, khóa SSH, token, dữ liệu log, file tạm hoặc output chứa bí mật vào commit.** Việc có `.gitignore` giúp giảm lỗi vô tình thêm file, nhưng không thay thế kiểm tra nội dung staged và kiểm soát secrets.

### Bước 3 — Commit thay đổi

```bash
git add inventories/staging/group_vars/app.yml
git diff --cached --check
git diff --cached
git commit -m "ansible: set staging app port to 8081"
```

Nên dùng commit message có động từ và phạm vi rõ ràng. `git diff --cached` quan trọng vì **commit lấy nội dung đã stage**, có thể khác với các chỉnh sửa chưa stage trong thư mục làm việc.

### Bước 4 — Push và tạo PR

```bash
git push -u origin change/staging-app-port-8081
```

Mở pull request trên nền tảng Git đang dùng (GitHub, GitLab hoặc hệ thống tương đương) từ branch này vào `main`. Đặt tiêu đề phản ánh *tác động*, ví dụ **“Ansible: đổi cổng ứng dụng staging sang 8081”**. PR cần nêu lý do, phạm vi và bằng chứng kiểm tra; không để reviewer tự suy luận tất cả từ diff.

### Bước 5 — Sửa theo review

Nếu reviewer yêu cầu sửa biến hoặc bổ sung kiểm tra, cập nhật **cùng branch PR**, commit bổ sung rồi push. Người review phải xem lại phần diff mới và kết quả CI tương ứng với commit mới.

Khi đã đáp ứng chính sách của repository, người có quyền merge PR. Sau merge, bản Git mới trở thành **nguồn cấu hình mong muốn**; triển khai lên máy sẽ diễn ra qua quy trình release/deployment được ủy quyền.

## 6. Mẫu mô tả pull request dành cho thay đổi Ansible

Một mô tả PR giúp người khác hiểu ý định mà không cần đọc ngược toàn bộ lịch sử:

```markdown
## Mục đích
Chuyển cổng ứng dụng staging từ 8080 sang 8081
để kiểm thử dịch vụ mới.

## Phạm vi thay đổi
- File: inventories/staging/group_vars/app.yml
- Nhóm máy: app trong staging
- Production: không sửa biến production
- Ảnh hưởng dự kiến: file cấu hình ứng dụng được render lại

## Kiểm tra
- [ ] git diff --check
- [ ] ansible-lint
- [ ] ansible-playbook --syntax-check
- [ ] ansible-playbook --check --diff trong staging
- [ ] Kiểm tra kết nối và health check sau triển khai staging

## Rủi ro và phụ thuộc
- Kiểm tra firewall, load balancer, monitoring và dịch vụ gọi cổng cũ
- Cập nhật thủ tục restart/reload nếu cần

## Hoàn nguyên
Đưa app_port về 8080 qua PR hoàn nguyên;
chạy lại pipeline triển khai staging và kiểm tra dịch vụ.
```

Trong PR thật, chỉ đánh dấu các bước **đã thực sự chạy và có bằng chứng**. Không ghi “đã kiểm tra production” nếu chỉ chạy lint trên máy cá nhân. Đính kèm log đã lược bỏ bí mật, môi trường kiểm tra, commit SHA và kết quả cụ thể.

## 7. Kiểm tra tự động trước khi yêu cầu reviewer phê duyệt

Một tập kiểm tra phù hợp có thể bắt đầu bằng:

```bash
# Thực hiện trong repository chứa playbook/inventory.
git diff --check

# Linter cần được cài riêng và có các phụ thuộc phù hợp.
ansible-lint playbooks/site.yml

# Kiểm tra cú pháp, không chạy task trên máy đích.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check
```

**Các lớp kiểm tra khác nhau:**

| Kiểm tra | Bắt được vấn đề gì? | Không đảm bảo điều gì? |
| --- | --- | --- |
| `git diff --check` | Lỗi khoảng trắng/conflict marker cơ bản trong thay đổi | Cú pháp YAML, logic Ansible, rò rỉ bí mật |
| `ansible-lint` | Quy tắc chất lượng, best practices và một số lỗi playbook/role | Hoạt động thực tế, mọi trường hợp logic runtime |
| `--syntax-check` | Các lỗi cú pháp/playbook mà Ansible xác định ở giai đoạn phân tích | Chạy thành công với mọi inventory, biến và dynamic include |
| `--list-hosts` | Xem nhóm máy được playbook chọn theo inventory và bộ lọc | Không xác minh quyền kết nối hoặc kết quả chạy |
| `--check` | Dự đoán thay đổi với module hỗ trợ check mode | Không mô phỏng hoàn hảo mọi module hoặc state phụ thuộc |
| `--diff` | Hiện khác biệt trước/sau của một số module | Không có diff cho mọi thay đổi; có thể lộ secrets |

Ví dụ xác nhận phạm vi host:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts
```

Lệnh này đặc biệt hữu ích khi một PR thay đổi inventory, tên nhóm, `hosts:` hoặc `--limit`. Đừng chỉ nhìn file đã sửa để đoán số lượng máy sẽ bị ảnh hưởng.

### Dùng check mode và diff mode một cách có điều kiện

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --check --diff --limit staging-app-01
```

`--check` yêu cầu Ansible **mô phỏng thay đổi**, còn `--diff` yêu cầu các module hỗ trợ hiển thị khác biệt; `--limit` thu hẹp tập host. Với ví dụ inventory ở trên, `staging-app-01` là tên host minh họa và cần thay bằng host thật khi thực hành.

Những giới hạn cần nhớ:

- Không phải module nào cũng hỗ trợ check mode hoặc diff mode; task không hỗ trợ có thể bị bỏ qua hay không có thông tin đầy đủ.
- Task phụ thuộc vào kết quả đăng ký (`register`) của bước trước có thể đánh giá khác ở check mode.
- Nếu playbook chủ động đặt `check_mode: false` cho một task, **task đó có thể thực hiện thay đổi ngay cả khi gọi `--check`**. Hãy rà soát trước khi thử trên hạ tầng thật.
- `--diff` có thể hiện mật khẩu hoặc nội dung template nhạy cảm; sử dụng `no_log: true` và/hoặc `diff: false` trên task thích hợp, đồng thời kiểm soát log và artifact CI.
- Một lần `--check --diff` thành công không thay thế test kết nối, kiểm tra ứng dụng và triển khai canary/staging thực tế.

Ví dụ task có thể chứa dữ liệu nhạy cảm:

```yaml
- name: Ghi cấu hình có token
  ansible.builtin.template:
    src: secret-app.conf.j2
    dest: /etc/example-app/secret.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
```

Không đưa đầu ra của lệnh giải mã Vault hoặc nội dung file secrets rõ lên PR để chứng minh kiểm tra đã chạy.

## 8. Gắn kiểm tra vào CI của pull request

Một PR tốt có các kiểm tra lặp lại được trên mỗi commit mới. Dưới đây là ví dụ workflow GitHub Actions **minh họa**; cần điều chỉnh phiên bản Ansible, runner, quyền truy cập và dependencies cho repository thực tế.

```yaml
name: Ansible PR checks

on:
  pull_request:
    paths:
      - "playbooks/**"
      - "roles/**"
      - "inventories/**"
      - "requirements.yml"
      - ".github/workflows/ansible-pr.yml"

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install Ansible tools
        run: python -m pip install ansible-core ansible-lint

      - name: Lint playbook
        run: ansible-lint playbooks/site.yml

      - name: Syntax check staging
        run: |
          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/site.yml --syntax-check

      - name: Syntax check production
        run: |
          ansible-playbook -i inventories/production/hosts.yml \
            playbooks/site.yml --syntax-check
```

Để chạy workflow minh họa này:

- Nếu project dùng collection/role bên ngoài, cần cài đúng phiên bản trước bước lint/syntax, ví dụ từ `requirements.yml` bằng lệnh `ansible-galaxy` phù hợp.
- Nếu có Ansible Vault, CI cần cung cấp mật khẩu qua secret backend **chỉ khi thực sự cần**; ưu tiên giới hạn quyền và tránh để PR không đáng tin chạy với production credentials.
- Nếu có custom modules/collections, cài chúng hoặc cấu hình đường dẫn trước khi kiểm tra.
- Nên khóa phiên bản các công cụ và action theo chính sách môi trường CI để kết quả lặp lại được. Mẫu trên không khóa phiên bản `ansible-core`/`ansible-lint`; với pipeline sản xuất cần quy định version cụ thể và lịch nâng cấp.
- Workflow trên **không chạy check mode trên máy production**. Việc thử nghiệm có kết nối thật nên thực hiện trong job/môi trường có quyền riêng, được phép sử dụng credential và phù hợp với chính sách an toàn.

**Lưu ý khi cấu hình required checks:** nếu branch protection yêu cầu job CI, cần bảo đảm job đó được kích hoạt cho mọi PR liên quan. Path filter quá hẹp có thể khiến required check không được báo cáo cho một số PR; tránh để trạng thái merge phụ thuộc vào một job không chạy hoặc chạy sai phạm vi.

## 9. Reviewer cần kiểm tra những gì trong diff?

Reviewer không chỉ xác nhận YAML hợp lệ. Họ cần đặt câu hỏi về **tác động thực tế** và khả năng quan sát/khu trú sự cố.

| Góc nhìn | Câu hỏi rà soát |
| --- | --- |
| **Mục đích** | Vấn đề nào được giải quyết? Yêu cầu/issue và kỳ vọng sau thay đổi là gì? |
| **Phạm vi** | Inventory, `hosts:` và `--limit` nào được dùng? Có thay đổi production ngoài dự định không? |
| **Biến và precedence** | Biến nằm ở `defaults`, `group_vars`, `host_vars` hay `extra-vars`? Có bị nguồn ưu tiên cao hơn ghi đè không? |
| **Logic task** | Task có dùng module đúng mục đích, có điều kiện `when` và `notify` phù hợp không? |
| **Idempotence** | Chạy lại playbook sau trạng thái đã ổn định có tiếp tục báo `changed` một cách không cần thiết không? |
| **Phụ thuộc** | Phiên bản collection/role, hệ điều hành, Python và service dependencies có tương thích không? |
| **Thay đổi dịch vụ** | Có restart, reload, đổi port, thay firewall, downtime hoặc lệch cấu hình giữa nhiều máy không? |
| **Bảo mật** | Có secret hoặc output nhạy cảm lọt vào Git, log, diff không? Quyền file, Vault và quyền CI có phù hợp không? |
| **Bằng chứng** | Đã có lint, syntax, inventory scope, staging/check mode và kết quả chạy thử nào? |
| **Rollback** | Nếu triển khai không đạt thì thay đổi nào cần hoàn nguyên, kiểm tra dịch vụ và dữ liệu ra sao? |

### Một ví dụ review vượt ra ngoài diff

Tác giả đổi:

```yaml
app_port: 8081
```

Nhưng role tạo cấu hình Nginx, template ứng dụng và health check lại tham chiếu ba biến khác nhau. Reviewer cần kiểm tra liệu việc thay `app_port` **có thực sự cập nhật toàn bộ đường đi request** hay không. Khi thấy thiếu thay đổi load balancer hoặc firewall, yêu cầu tác giả sửa PR hoặc giải thích tại sao không cần sửa.

Một nhận xét review hữu ích nên **chỉ rõ tình huống và tác động**, ví dụ:

> Khi staging đổi sang cổng 8081, health check hiện vẫn gọi cổng 8080. Có thể cập nhật health check trong cùng PR và bổ sung kết quả thử sau triển khai không?

Nhận xét dạng này giúp tác giả hành động cụ thể và reviewer có tiêu chí xác nhận sau khi sửa.

## 10. Branch protection, CODEOWNERS và quyền phê duyệt

Với repository chia sẻ, thiết lập quy tắc branch protection hoặc rulesets giúp bảo vệ nhánh chuẩn. Tùy nền tảng và quyền truy cập, có thể yêu cầu:

- Merge qua pull request thay vì push trực tiếp vào nhánh protected.
- Một hoặc nhiều người có quyền phù hợp phê duyệt.
- Required CI checks hoàn tất với trạng thái được chấp nhận.
- Những trao đổi cần giải quyết trước khi merge.
- Reviewer/code owner cho khu vực nhạy cảm như inventory production, Vault và pipeline triển khai.

Ví dụ nội dung `.github/CODEOWNERS` cho GitHub (**`@example-org/infra-team` là định danh minh họa, cần thay bằng team tồn tại và có quyền phù hợp**):

```text
/inventories/production/ @example-org/infra-team
/roles/                  @example-org/infra-team
/.github/workflows/      @example-org/infra-team
```

CODEOWNERS giúp yêu cầu đúng người xem xét các đường dẫn liên quan, nhưng **không tự bảo đảm bắt buộc phải được phê duyệt** nếu chưa thiết lập quy tắc repository phù hợp. Số lượng reviewer, yêu cầu review từ code owner và quyền bypass phụ thuộc vào cấu hình thực tế của nền tảng.

### PR sửa production nên có kiểm soát chặt hơn

Nếu thay đổi làm đổi cấu hình production, nên yêu cầu tác giả mô tả rõ:

- Có bao nhiêu máy và dịch vụ bị ảnh hưởng; có thể triển khai theo `serial`/canary hay không.
- Có cửa sổ bảo trì hoặc thay đổi ngoài giờ cao điểm không.
- Ai theo dõi health check/log/metrics sau khi triển khai.
- Điều kiện **dừng rollout** nếu số lỗi tăng, dịch vụ không lên hoặc cấu hình mới làm mất kết nối.
- Kế hoạch phục hồi phiên bản ứng dụng, cấu hình và dữ liệu nếu thay đổi không tương thích.

Phê duyệt PR là quyết định chấp nhận **mã nguồn và kế hoạch**; vẫn cần quyền và cơ chế kiểm soát triển khai production theo chính sách của tổ chức.

## 11. Secrets, Ansible Vault và nội dung được phép commit

Ansible Vault giúp mã hóa file hoặc giá trị biến trước khi lưu trong repository. Tuy nhiên, mã hóa không thay thế review hoặc chính sách quản lý khóa.

| Loại file/dữ liệu | Có thể đưa vào Git? | Lưu ý |
| --- | --- | --- |
| Playbook, role, template không chứa bí mật rõ | Có | Rà soát tác động và quyền file đích |
| Inventory tên host, nhóm, biến không nhạy cảm | Tùy chính sách tổ chức | Metadata hạ tầng nội bộ có thể nhạy cảm |
| Nội dung bí mật được mã hóa bằng Ansible Vault | Có thể, nếu chính sách cho phép | Bảo vệ nguồn mật khẩu và hạn chế quyền đọc repository |
| Mật khẩu Vault, private key SSH, token rõ | Không | Dùng secret manager, password client hoặc cơ chế bảo mật được phê duyệt |
| File tạm sau khi giải mã, output có secret | Không | Tránh commit, cache và artifact CI |

Với PR thay đổi file Vault đã mã hóa, reviewer có thể **không nhìn thấy diff nội dung rõ**. Phương án kiểm tra là dùng quy trình riêng có quyền phù hợp để xác thực file giải mã đúng định dạng, đúng key và không chứa secret ngoài phạm vi; chỉ ghi nhận kết quả xác minh vào PR, **không dán giá trị giải mã vào comment**.

Lưu ý rằng `ansible-vault view` và `ansible-vault decrypt` có thể làm xuất hiện nội dung rõ ở terminal hoặc trên đĩa. Cần quyết định nơi chạy, người được phép xem và cách xóa/giữ dữ liệu tạm theo chính sách.

Khi PR sửa `no_log`, `diff`, template chứa mật khẩu hoặc pipeline logging, reviewer nên xem đó là thay đổi có tác động bảo mật chứ không chỉ là chỉnh formatting.

## 12. Merge, triển khai và xác nhận cấu hình

Sau khi PR đã được phê duyệt, một quy trình triển khai có thể thực hiện:

1. Lấy đúng **commit đã merge** hoặc bản release được phê duyệt.
2. Chuẩn bị Ansible runtime, pinned dependencies và credentials từ nguồn an toàn.
3. Xác định chính xác inventory và phạm vi triển khai.
4. Áp dụng thay đổi trên nhóm thử nghiệm/canary trước nếu phù hợp.
5. Chạy playbook lên phần còn lại của môi trường theo chính sách rollout.
6. Kiểm tra trạng thái dịch vụ, health check và metrics sau triển khai.
7. Lưu thông tin phiên bản, thời điểm, inventory, kết quả và người chịu trách nhiệm triển khai để truy vết.

Ví dụ câu lệnh minh họa cho người vận hành khi đã có quyền, inventory thật và kế hoạch triển khai:

```bash
# Xem phạm vi trước.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

# Dự đoán khác biệt trên một máy staging.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --check --diff --limit staging-app-01

# Chỉ triển khai thực sự khi đã được phê duyệt trong quy trình.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit staging-app-01
```

Ví dụ host và đường dẫn chỉ minh họa. Để triển khai thực, thay các giá trị bằng hệ thống của bạn, kiểm tra credential, quyền nâng cấp và kết nối. Các lệnh chạy Ansible không tự thực hiện trong lúc tạo hoặc review PR.

## 13. Hoàn nguyên bằng Git khác khôi phục máy đích

Giả sử PR đổi `app_port` từ `8080` sang `8081` đã merge và deploy, nhưng health check thất bại. Nhóm có thể:

1. Dừng rollout tới các máy còn lại.
2. Khôi phục commit cấu hình mong muốn trong Git, ví dụ tạo **revert commit** đối với commit triển khai đã merge. Với repository dùng squash merge, `git revert <commit-sha>` có thể là một lựa chọn; với merge commit, cú pháp và cách chọn parent cần được xem xét riêng.
3. Tạo/review PR hoàn nguyên theo chính sách, hoặc dùng quy trình thay đổi khẩn cấp được phê duyệt.
4. Chạy pipeline để **áp dụng lại** cấu hình mong muốn xuống máy đích.
5. Xác nhận ứng dụng, port, health check, log và metrics đã trở về trạng thái phù hợp.

**Git revert chỉ tạo một thay đổi lịch sử Git; nó không trực tiếp sửa file trên máy đích.** Ngoài ra, một số tác động như migration dữ liệu, mất phiên hoặc thay đổi API không thể được đảo ngược chỉ bằng việc render lại template. Kế hoạch rollback cần tính đến khả năng tương thích ứng dụng và dữ liệu thực tế.

### Nếu có configuration drift thì sao?

*Configuration drift* xảy ra khi trạng thái máy đích lệch khỏi trạng thái mà repository và playbook mô tả, ví dụ ai đó sửa `/etc/example-app/app.ini` trực tiếp qua SSH mà không commit.

Git chỉ cho biết trạng thái **mong muốn được version control**. Để phát hiện drift, cần kiểm tra trạng thái thật qua Ansible (ví dụ check mode với module hỗ trợ), so sánh cấu hình/giám sát hoặc công cụ inventory/audit phù hợp. Khi phát hiện drift, xác định nguyên nhân trước khi tự động ghi đè — có thể máy đang ở trạng thái khắc phục sự cố có chủ đích.

## 14. Bài thực hành: tự thiết kế một PR an toàn

Giả sử repository đang dùng inventory staging và production như mục 3. Bạn nhận yêu cầu: **tăng `app_port` ở staging từ `8080` lên `8081` để kiểm thử, production chưa thay đổi**.

Thực hiện trên một repository thử nghiệm hoặc một branch được cấp quyền:

1. Tạo feature branch từ nhánh chuẩn.
2. Sửa riêng `inventories/staging/group_vars/app.yml` và xem `git diff`.
3. Xem các vị trí sử dụng `app_port` trong role, template và phần cấu hình health check.
4. Chạy `git diff --check`, `ansible-lint` (nếu đã cài) và `--syntax-check` cho staging và production.
5. Xem `--list-hosts` của staging; kiểm tra `--check --diff` khi có môi trường thực nghiệm được cấp phép.
6. Viết mô tả PR theo mẫu ở mục 6, nêu rủi ro mạng, phương pháp kiểm chứng và rollback.
7. Đặt ít nhất một câu hỏi review dành cho người không trực tiếp viết thay đổi: **“Yếu tố nào ngoài biến `app_port` phải cập nhật hoặc kiểm tra?”**

### Gợi ý đánh giá kết quả

Một bài thực hành đạt yêu cầu khi:

- **Scope đúng**: diff không vô tình sửa inventory production hoặc secret rõ.
- **Ý định rõ**: người review hiểu tại sao đổi cổng và ảnh hưởng tới máy/dịch vụ nào.
- **Có chứng cứ**: phân biệt các check đã chạy và check chỉ dự kiến.
- **Có đánh giá tác động**: cân nhắc template, service reload, firewall, load balancer và health check.
- **Có đường quay lại**: nêu cách phục hồi Git và chạy lại playbook, sau đó xác nhận trạng thái thực tế.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Merge PR nghĩa là production đã đổi cấu hình.” | Merge đổi mã nguồn Git; Ansible còn cần được chạy bởi quy trình triển khai có quyền. |
| “PR chỉ một dòng biến nên có thể bỏ review.” | Một biến có thể ảnh hưởng tới nhiều template, nhóm máy và phụ thuộc. |
| “`--syntax-check` pass là playbook chắc chắn chạy đúng.” | Cú pháp hợp lệ chưa xác nhận biến runtime, kết nối, quyền hay trạng thái dịch vụ. |
| “`--check` chắc chắn không tác động gì tới máy.” | Module không hỗ trợ hoặc task đặt `check_mode: false` có thể khiến mô phỏng không như kỳ vọng; cần đọc logic trước khi chạy. |
| “`--diff` an toàn để đính kèm nguyên vẹn vào PR.” | Diff có thể chứa bí mật hoặc metadata nhạy cảm. |
| “Đã dùng Vault thì mọi secret đều an toàn.” | Mật khẩu Vault, quyền CI và output sau giải mã vẫn cần kiểm soát. |
| “`git revert` tự khôi phục production.” | Cần triển khai lại cấu hình phù hợp và kiểm tra ứng dụng/dữ liệu. |
| “Reviewer chỉ cần kiểm tra YAML và format.” | Cần xem tác động hạ tầng, vận hành, an toàn, khả năng kiểm chứng và rollback. |

## 16. Câu hỏi tự kiểm tra

**Câu 1.** Tại sao nên sửa `inventories/staging/group_vars/app.yml` thay vì đổi trực tiếp port trong `roles/app_config/templates/app.ini.j2` khi chỉ staging cần giá trị mới?

**Đáp án:** Vì template là logic dùng chung giữa các môi trường, còn biến ở inventory staging thể hiện giá trị riêng của staging. Sửa template trực tiếp có thể ảnh hưởng production và làm khó tái sử dụng.

**Câu 2.** PR đã pass `--syntax-check` nhưng deployment thất bại do máy đích không có quyền ghi `/etc/example-app/app.ini`. CI có “sai” không?

**Đáp án:** Không nhất thiết. Syntax check chỉ xác minh phần cú pháp có thể phân tích; quyền trên máy đích là điều kiện runtime cần kiểm tra hoặc thử trong môi trường phù hợp.

**Câu 3.** Reviewer thấy `--diff` chứa token của ứng dụng. Nên làm gì?

**Đáp án:** Không phân phối output đó; xử lý theo quy trình bảo mật vì secret có thể đã bị lộ, xem lại quyền và rotation nếu cần. Điều chỉnh task bằng `no_log: true` hoặc `diff: false` phù hợp, kiểm tra cách CI lưu logs/artifacts.

**Câu 4.** Một PR sửa cả `staging` và `production` nhưng mô tả chỉ nói staging. Review nên yêu cầu gì?

**Đáp án:** Làm rõ và thu hẹp phạm vi hoặc bổ sung lý do, kế hoạch kiểm tra, phê duyệt và rollout riêng cho production. Cần đối chiếu diff với mục tiêu.

**Câu 5.** PR đã được revert trên Git, nhưng máy production vẫn chạy cấu hình cũ của PR lỗi. Tại sao?

**Đáp án:** Vì revert chỉ thay đổi nguồn trong Git; chưa chạy Ansible hoặc quy trình triển khai tương ứng để áp dụng trạng thái mới xuống máy. Ngoài ra, thay đổi đã ảnh hưởng đến service/dữ liệu có thể cần bước phục hồi riêng.

## Ghi nhớ

- **Git** quản lý phiên bản cấu hình mong muốn; **PR** là nơi thảo luận, kiểm chứng và phê duyệt phạm vi thay đổi.
- Giữ **logic chung** trong playbook/roles/collections, đưa khác biệt môi trường vào inventory và biến có phạm vi rõ.
- Review thay đổi theo chuỗi **inventory → biến → task/template → máy/dịch vụ chịu tác động**.
- Kết hợp **lint, syntax check, xác nhận host, check/diff mode và thử staging**, nhưng hiểu giới hạn của mỗi công cụ.
- Bảo vệ **secrets và thông tin hạ tầng nhạy cảm** trong Git, log và output của CI.
- **Merge ≠ deploy; revert ≠ rollback hệ thống**. Cần quy trình triển khai/khôi phục có kiểm chứng và theo dõi drift.

### Tài liệu tham khảo

- [Ansible Documentation — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): cơ chế, giới hạn của check/diff mode và nguy cơ hiển thị dữ liệu nhạy cảm.
- [Ansible Documentation — ansible-playbook](https://docs.ansible.com/projects/ansible/latest/ansible-playbook.html): `--syntax-check`, `--list-hosts`, `--check`, `--diff` và `--limit`.
- [Ansible Documentation — Inventory basics](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): tổ chức inventory, nhóm host và biến môi trường.
- [ansible-lint Documentation](https://ansible.readthedocs.io/projects/lint/): quy tắc kiểm tra chất lượng playbook/role.
- [GitHub Docs — About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches): required checks và yêu cầu review.
- [GitHub Docs — About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners): vai trò của `CODEOWNERS` trong yêu cầu review.
