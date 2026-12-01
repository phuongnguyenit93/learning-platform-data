# Tích hợp Ansible Vault vào chạy cục bộ, CI và nền tảng điều khiển

## 1. Vấn đề cần giải quyết

Playbook Ansible thường cần mật khẩu cơ sở dữ liệu, khóa API, thông tin xác thực hoặc các biến nhạy cảm khác để cấu hình hạ tầng. Nếu lưu trực tiếp chúng trong `group_vars`, `host_vars` hay role rồi đẩy lên Git, bất kỳ ai đọc được repository đều có thể thấy bí mật. **Ansible Vault** cho phép mã hóa tệp hoặc giá trị biến, đồng thời cho phép Ansible giải mã chúng khi thực thi playbook với đúng mật khẩu Vault.

Trong lộ trình quản lý cấu hình hạ tầng bằng Ansible, sau khi đã biết inventory, playbook, roles và biến Jinja2, bước tiếp theo là bảo đảm **cùng nội dung mã hóa có thể được sử dụng đúng cách trên máy cá nhân, hệ thống CI và Automation Controller/AWX**. Khác biệt chính giữa ba môi trường là *ai cung cấp khóa giải mã, khóa được giữ ở đâu và ai được phép kích hoạt việc sử dụng khóa*.

Kết thúc bài học, bạn có thể:

- Thiết kế nơi lưu dữ liệu Vault và phân biệt nội dung mã hóa với mật khẩu giải mã.
- Tạo và sử dụng tệp Vault trong một playbook chạy từ máy điều khiển cục bộ.
- Cung cấp mật khẩu Vault cho CI mà không đặt nó trong repository hoặc câu lệnh hiện ra trong log.
- Gắn Vault credential vào job template trên Automation Controller/AWX.
- Kiểm tra quyền truy cập, vận hành nhiều môi trường, xử lý sự cố và lập kế hoạch luân chuyển mật khẩu.

**Giới hạn cần hiểu:** Vault bảo vệ dữ liệu **khi lưu trữ** trong tệp đã mã hóa. Khi playbook giải mã để dùng, giá trị trở thành dữ liệu rõ trong bộ nhớ tiến trình và có thể được ghi xuống máy đích hoặc lộ qua log nếu task cấu hình bất cẩn. Vault không tự thay thế việc phân quyền, bảo vệ kết nối SSH, quản lý bí mật tập trung hay kiểm toán quyền truy cập.

## 2. Ba thành phần trong luồng tích hợp

| Thành phần | Chức năng | Nơi lưu phù hợp |
|---|---|---|
| Tệp/giá trị đã mã hóa | Chứa biến nhạy cảm ở dạng ciphertext, thường bắt đầu bằng `$ANSIBLE_VAULT;...` | Repository Git được kiểm soát quyền, artifact dự án |
| Mật khẩu/khóa giải mã Vault | Cho phép Ansible mở ciphertext để sử dụng biến | Secret manager, kho CI secrets, Vault credential trên Controller, hoặc do người vận hành nhập |
| Playbook, inventory, role | Tham chiếu đến biến đã được giải mã trong khi thực thi | Repository chứa mã tự động hóa |

Một mật khẩu Vault không phải là mật khẩu SSH đến managed node. Trong một lần chạy, hệ thống có thể cần **cả credential để kết nối máy đích lẫn credential để giải mã tệp Vault**. Mỗi loại có mục đích và vòng đời riêng.

```mermaid
flowchart TD
    R[Repository: playbook + tệp Vault mã hóa] --> E[Ansible runtime]
    K[Mật khẩu Vault từ nguồn an toàn] --> E
    E --> D[Giải mã biến trong bộ nhớ]
    D --> T[Tasks và Jinja2 sử dụng biến]
    T --> H[Managed hosts qua kết nối đã xác thực]
```

**Vault ID** như `dev` hoặc `prod` là nhãn giúp Ansible chọn bí mật giải mã tương ứng. Tên nhãn tự nó **không phải lớp bảo mật**; việc bảo vệ phụ thuộc mật khẩu thực tế, cách lưu trữ và phân quyền sử dụng. Với môi trường có dữ liệu nhạy cảm riêng, nên dùng các mật khẩu khác nhau và quy trình cấp quyền riêng.

## 3. Cấu trúc dự án minh họa

Giả sử cần triển khai cấu hình ứng dụng trên nhóm `appservers` ở môi trường production. Một bố cục có thể là:

```text
ansible-project/
├── inventory/
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
│           └── appservers/
│               └── vault.yml        # Nội dung mã hóa bằng Ansible Vault
├── templates/
│   └── app-config.json.j2
└── site.yml
```

Inventory khai báo máy đích (địa chỉ ví dụ dùng dải IP dành cho tài liệu):

```yaml
# inventory/production/hosts.yml
all:
  children:
    appservers:
      hosts:
        app01.example.test:
          ansible_host: 192.0.2.10
```

Tệp `inventory/production/group_vars/appservers/vault.yml` nằm dưới `group_vars` tương ứng nhóm `appservers`. Khi playbook dùng inventory này, Ansible có thể nạp các biến của nhóm theo quy ước. Tệp Vault nên chứa những biến bí mật dành cho nhóm; các giá trị bình thường như cổng, tên dịch vụ, đường dẫn cấu hình có thể nằm trong tệp biến không mã hóa để dễ review thay đổi.

Ví dụ một biến được **nhập trong trình soạn thảo của Ansible Vault**:

```yaml
# Nội dung logic trước khi được Vault mã hóa; không commit dạng này.
vault_app_db_password: "<nhập mật khẩu thật trong trình soạn thảo Vault>"
```

Trong repository, nội dung tệp sau mã hóa không còn là YAML có thể đọc trực tiếp; thay vào đó, nó chứa phần đầu `$ANSIBLE_VAULT;...` và dữ liệu mã hóa. Không tạo một tệp plaintext riêng trong repository chỉ để chuẩn bị cho thao tác mã hóa nếu quy trình cho phép nhập trực tiếp bằng `ansible-vault create`.

Template JSON sử dụng biến được giải mã:

```jinja2
{# templates/app-config.json.j2 #}
{
  "database": {
    "username": "app",
    "password": {{ vault_app_db_password | to_json }}
  }
}
```

Bộ lọc `to_json` tạo chuỗi JSON hợp lệ ngay cả khi mật khẩu có dấu nháy hoặc ký tự đặc biệt. Tệp cấu hình sinh ra trên managed node **chứa giá trị rõ**, vì vậy cần cấp quyền filesystem phù hợp và xem xét bảo vệ bản sao lưu của máy đích.

Playbook sử dụng template:

```yaml
# site.yml
---
- name: Trien khai cau hinh ung dung
  hosts: appservers
  become: true
  tasks:
    - name: Ghi cau hinh co thong tin nhay cam
      ansible.builtin.template:
        src: templates/app-config.json.j2
        dest: /etc/myapp/app-config.json
        owner: root
        group: root
        mode: "0600"
      no_log: true
```

Ví dụ giả định thư mục `/etc/myapp` đã tồn tại và runtime có quyền ghi. Trong hệ thống thật, role tạo thư mục trước, xác định user dịch vụ cần đọc cấu hình và đặt quyền theo nguyên tắc tối thiểu. `no_log: true` giúp tránh hiển thị chi tiết nhạy cảm của task trong output Ansible, nhưng không bảo vệ tệp kết quả trên máy đích hoặc dữ liệu do ứng dụng tự ghi log.

## 4. Chạy cục bộ: người vận hành nhập mật khẩu

### 4.1. Tạo tệp mã hóa

Từ thư mục gốc dự án, chuẩn bị cấu trúc thư mục trước rồi dùng:

```bash
ansible-vault create \
  --vault-id prod@prompt \
  inventory/production/group_vars/appservers/vault.yml
```

Ansible sẽ hỏi mật khẩu Vault và mở trình soạn thảo để nhập YAML như ví dụ ở mục 3. Khi lưu và đóng, tệp được ghi ở dạng mã hóa. Mật khẩu Vault phải được lưu trong kho bí mật an toàn của đội vận hành; nếu mất mật khẩu và không có bản sao hợp lệ, **không thể giải mã nội dung bằng cách hỏi lại Ansible**.

Một số thao tác thường dùng:

```bash
# Sua noi dung ma hoa qua trinh soan thao Vault.
ansible-vault edit \
  --vault-id prod@prompt \
  inventory/production/group_vars/appservers/vault.yml

# Chi xem khi dang dung terminal rieng va duoc phep doc bi mat.
ansible-vault view \
  --vault-id prod@prompt \
  inventory/production/group_vars/appservers/vault.yml
```

`view` in dữ liệu đã giải mã ra terminal; không chạy trong pipeline ghi log hoặc phiên chia sẻ màn hình. Khi `edit` hoạt động, editor có thể tạo tệp tạm chứa plaintext; cần dùng máy đáng tin cậy và kiểm tra quyền, thư mục tạm, chính sách swap/backup theo yêu cầu tổ chức.

### 4.2. Chạy playbook với mật khẩu Vault

```bash
# Kiem tra cu phap voi Vault ID phu hop.
ansible-playbook \
  -i inventory/production/hosts.yml \
  site.yml \
  --vault-id prod@prompt \
  --syntax-check

# Du bao thay doi tren moi truong da duoc phep truy cap.
ansible-playbook \
  -i inventory/production/hosts.yml \
  site.yml \
  --vault-id prod@prompt \
  --check

# Trien khai sau khi da danh gia va phe duyet thay doi.
ansible-playbook \
  -i inventory/production/hosts.yml \
  site.yml \
  --vault-id prod@prompt
```

Các câu lệnh trên dùng `prod@prompt`, nghĩa là người chạy được hỏi mật khẩu khi Ansible cần giải mã. Hệ thống chạy playbook vẫn cần phương thức SSH hoặc connection plugin và quyền `become` hợp lệ. `--syntax-check` không thay thế kiểm thử chức năng, còn `--check` chỉ mô phỏng theo mức module hỗ trợ; không chứng minh deployment sẽ thành công. Cân nhắc cẩn thận `--diff` vì khác biệt nội dung nhạy cảm có thể bị ghi ra output; không bật nó bừa bãi cho các task xử lý secret.

### 4.3. Dùng tệp mật khẩu hoặc script cấp mật khẩu

Trong một số môi trường đã kiểm soát, CLI có thể dùng tệp chứa mật khẩu Vault hoặc script thực thi trả mật khẩu qua standard output:

```bash
# Duong dan minh hoa den tep mat khau da duoc bao ve.
ansible-playbook -i inventory/production/hosts.yml site.yml \
  --vault-id prod@/secure/path/prod-vault-password.txt

# Hoac script doc bi mat tu kho duoc phep truy cap.
ansible-playbook -i inventory/production/hosts.yml site.yml \
  --vault-id prod@/secure/path/get-vault-password.sh
```

Không lưu `prod-vault-password.txt` trong repository, không cấp quyền đọc cho mọi user và không ghi mật khẩu ra log. Nếu dùng script, **stdout chỉ chứa mật khẩu**; thông báo lỗi nên gửi đến stderr mà không tiết lộ nội dung. Script cần được kiểm soát quyền chạy và xác thực đúng với kho bí mật. Đường dẫn trong ví dụ chỉ là placeholder, không phải đường dẫn thật có sẵn.

Ngoài `--vault-id`, Ansible còn hỗ trợ `--ask-vault-pass` cho trường hợp mật khẩu đơn giản, hoặc `--vault-password-file` khi cấu hình không dùng nhiều Vault ID. Với môi trường `dev`/`prod`, nên đặt Vault ID rõ ràng để giảm khả năng dùng sai bí mật.

## 5. Tích hợp Vault trong CI: không có người nhập mật khẩu

Runner CI thường không có terminal để nhập mật khẩu tương tác. Do đó, **CI phải nhận mật khẩu giải mã từ tính năng quản lý secrets hoặc một hệ quản lý bí mật đã phê duyệt tại thời điểm chạy**. Repository chỉ chứa tệp mã hóa và playbook. Tránh ba lỗi phổ biến: hardcode mật khẩu trong YAML pipeline, viết mật khẩu vào tham số CLI, và in toàn bộ biến môi trường vào log.

### 5.1. Luồng triển khai CI

```mermaid
flowchart LR
    G[Git: playbook + Vault ciphertext] --> C[CI runner]
    S[CI secret store] --> J[Biến môi trường của job được cấp quyền]
    J --> F[Tệp tạm riêng tư trên runner]
    F --> C
    C --> A[ansible-playbook --vault-id]
    A --> P[Kiểm thử hoặc triển khai được phê duyệt]
    C --> X[Dọn tệp tạm khi job kết thúc]
```

Trước khi chạy, đội vận hành nên xác định: job nào được phép đọc secret `prod`, ai có quyền kích hoạt job, nhánh hoặc môi trường nào được triển khai, runner có tin cậy hay không, và log/artifact được giữ bao lâu. Một job kiểm thử từ pull request không đáng tin cậy **không nên tự động được cấp mật khẩu production**.

### 5.2. Ví dụ bước chạy trong GitHub Actions

Ví dụ dưới đây minh họa cách đưa secret có tên `PROD_ANSIBLE_VAULT_PASSWORD` vào bước thực thi. Dự án giả định đã có `requirements-control.txt` khóa phiên bản công cụ Ansible, inventory tương ứng và phương thức kết nối máy đích do runner được cấp quyền. Secret phải được cấu hình sẵn tại GitHub Actions environment `production` hoặc phạm vi secret phù hợp.

```yaml
# .github/workflows/ansible-check.yml — ví dụ minh họa, không phải file được tạo trong bài.
name: Ansible check with Vault

on:
  workflow_dispatch:

jobs:
  check-production:
    runs-on: ubuntu-latest
    environment: production
    steps:
      - name: Lay repository
        uses: actions/checkout@v4

      - name: Cai Ansible theo phien ban du an
        run: python -m pip install -r requirements-control.txt

      - name: Chay che do check voi Vault
        shell: bash
        env:
          VAULT_PASSWORD_FROM_CI: ${{ secrets.PROD_ANSIBLE_VAULT_PASSWORD }}
        run: |
          set -euo pipefail
          umask 077
          vault_password_file="$(mktemp)"
          trap 'rm -f "$vault_password_file"' EXIT
          printf '%s' "$VAULT_PASSWORD_FROM_CI" > "$vault_password_file"

          ansible-playbook \
            -i inventory/production/hosts.yml \
            site.yml \
            --vault-id "prod@$vault_password_file" \
            --check
```

Ở ví dụ này, runner tạo tệp tạm với quyền mặc định được giới hạn bởi `umask 077`. Lệnh `printf` truyền secret từ biến môi trường sang tệp mà Ansible có thể đọc. `trap` xóa tệp tạm khi shell kết thúc, kể cả khi lệnh `ansible-playbook` trả lỗi thông thường. Đây là **biện pháp giảm rủi ro trong thời gian chạy**, không phải bảo đảm xóa dữ liệu vật lý khỏi đĩa; nên ưu tiên runner cô lập, dùng một lần và chính sách bảo mật của nền tảng CI.

Điểm cần kiểm soát:

- `workflow_dispatch` giúp khởi chạy thủ công trong ví dụ. Khi bổ sung trigger từ commit/PR, phải đặt điều kiện cấp secret và chính sách approval phù hợp; không cấp Vault password production cho mã đến từ nguồn chưa được tin cậy.
- `environment: production` chỉ mang ý nghĩa kiểm soát khi repository đã cấu hình các quy tắc bảo vệ môi trường thích hợp.
- `requirements-control.txt` chỉ là tên tệp giả định của dự án; nó cần chứa phiên bản Ansible đã được kiểm chứng. Khi dùng collection bên ngoài `ansible.builtin`, cài thêm collection từ `requirements.yml` đã khóa bản.
- Lệnh `--check` có thể cần kết nối máy thật và vẫn có giới hạn; nên thử trên inventory/lab phù hợp trước khi dùng production.
- Không bật debug shell (`set -x`), không `echo` mật khẩu, không đưa tệp mật khẩu vào cache, artifact hoặc file được commit.
- `no_log: true` cần được đặt ở task có nguy cơ lộ secret; đồng thời tránh lưu ciphertext và log có bản giải mã cạnh nhau trong artifact.

### 5.3. Tương đương trên GitLab CI, Jenkins hoặc runner khác

Nguyên tắc độc lập nhà cung cấp: hệ thống CI cấp **một secret được bảo vệ** cho job hợp lệ, job chuyển secret sang nguồn được Ansible đọc (`--vault-id` hoặc secret script), rồi hủy nguồn tạm sau khi chạy. Với GitLab, thường dùng biến CI được bảo vệ/masked hoặc secret từ Vault bên ngoài; với Jenkins, dùng credential binding và cơ chế cấp quyền job; với container runner, kiểm tra lifetime của volume/temporary filesystem. Tên API và cú pháp cấu hình phụ thuộc hệ thống, nhưng không nên chuyển bí mật vào tham số câu lệnh hiển thị trong process list hoặc pipeline log.

Không phụ thuộc vào việc một nền tảng CI có chức năng mask log để an toàn tuyệt đối: công cụ ngoài Ansible, task `debug`, exception traceback, artifacts hoặc log ứng dụng vẫn có thể tiết lộ dữ liệu nếu cấu hình sai.

## 6. Tích hợp Vault trên Automation Controller và AWX

**Automation Controller** (trong Red Hat Ansible Automation Platform) và **AWX** cho phép cấu hình credential để job sử dụng mật khẩu Vault mà không yêu cầu người kích hoạt job nhập trong shell. Tên trường hoặc vị trí menu có thể thay đổi theo phiên bản, nhưng các đối tượng vận hành chính vẫn tương tự.

| Đối tượng | Chức năng trong ví dụ |
|---|---|
| Project | Đồng bộ playbook và tệp Vault đã mã hóa từ repository hoặc nguồn dự án được quản lý |
| Inventory | Xác định nhóm `appservers` và máy đích được phép cấu hình |
| Execution Environment | Cung cấp `ansible-core`, collections và thư viện thực thi |
| Machine credential | Cung cấp thông tin xác thực để kết nối managed host qua SSH/WinRM phù hợp |
| Vault credential | Cung cấp mật khẩu giải mã Vault cho job và Vault Identifier tương ứng |
| Job Template | Gắn project, inventory, playbook, execution environment và credential vào một lần chạy chuẩn hóa |

### 6.1. Cấu hình Vault credential

1. Trong giao diện Controller/AWX, tạo một **Credential** có loại **Vault**.
2. Đặt tên có ngữ cảnh, ví dụ `vault-production-app`, và nhập **Vault Password** từ kho bí mật được phê duyệt.
3. Nếu tệp được mã hóa bằng `--vault-id prod@...`, đặt trường **Vault Identifier** là `prod` để khớp với nhãn được dùng trong nội dung mã hóa.
4. Hạn chế người có quyền xem, sửa hoặc sử dụng credential theo vai trò của đội vận hành; không chia sẻ credential production cho job kiểm thử không đáng tin cậy.
5. Không sao chép mật khẩu vào **Extra Variables**, survey field, log hoặc tệp cấu hình trong project.

Khi tổ chức tách `dev` và `prod`, nên có các credential và chính sách sử dụng riêng. Nhãn Vault ID giúp định tuyến credential; một credential được gắn nhãn đúng vẫn phải có **mật khẩu thực sự khớp** để giải mã thành công.

### 6.2. Gắn credential vào Job Template

1. Tạo hoặc mở Job Template chứa `site.yml` của project đã đồng bộ.
2. Chọn đúng inventory và execution environment với collection, plugin và phiên bản Ansible phù hợp.
3. Gắn **Machine credential** để kết nối managed hosts và **Vault credential** để giải mã dữ liệu.
4. Thiết lập `Privilege Escalation` theo nhu cầu của playbook; cấp riêng mật khẩu `become` nếu môi trường yêu cầu.
5. Bật **Check** mode cho lượt kiểm tra đầu tiên nếu workflow và phiên bản Controller hỗ trợ, đọc log task và `changed`, rồi chỉ chạy Apply/Run khi được phê duyệt.

Khi job chạy, Controller chuẩn bị thông tin xác thực cho runtime và Ansible dùng credential được gắn để mở ciphertext. **Không cần thêm mật khẩu Vault vào repository hay đặt `--vault-id prod@prompt` trong playbook.** Nếu job thất bại khi giải mã, kiểm tra credential được gắn, Vault Identifier và định dạng ciphertext; nếu lỗi SSH, kiểm tra Machine credential riêng.

### 6.3. Khả năng tái tạo và phân quyền vận hành

- Dùng project revision và execution environment cố định để giảm khác biệt giữa các job.
- Phân quyền người có thể chạy job, sửa credential, sửa inventory và thay đổi job template. Người có quyền chạy job dùng Vault credential có thể gián tiếp khiến playbook thực hiện thao tác với bí mật; quyền này cần được đánh giá như quyền tiếp cận dữ liệu nhạy cảm.
- Thiết lập lịch sử job, audit và phê duyệt thay đổi; tránh để secrets xuất hiện trong job stdout, event payload hoặc callback bên ngoài.
- Dùng cùng một quy ước tên biến Vault giữa local, CI và Controller. Khi thực sự cần dùng nhiều Vault ID, cấu hình credential tương ứng và kiểm tra từng nguồn giải mã.

## 7. So sánh ba cách chạy

| Tiêu chí | Máy cục bộ | CI runner | Controller / AWX |
|---|---|---|---|
| Nguồn mật khẩu Vault | Người nhập qua `prompt` hoặc kho bí mật cục bộ | CI secret store / external secret manager | Vault credential được quản lý bởi nền tảng |
| Cách đưa vào Ansible | `--vault-id prod@prompt` hoặc file/script an toàn | Tệp tạm/script từ secret được cấp cho job | Gắn Vault credential vào Job Template |
| Kiểm soát ai được chạy | Quyền tài khoản cá nhân, quyền đọc repo/inventory | Rule nhánh, môi trường, approval và job permissions | RBAC, Project, Inventory, Job Template, Credential |
| Rủi ro nổi bật | Shell history, terminal chia sẻ, editor tạm | Runner hoặc artifact rò rỉ, untrusted PR | Gắn sai credential, quyền chạy job quá rộng, log nhạy cảm |
| Kiểm chứng | `ansible-playbook --syntax-check`, `--check` | Job kiểm tra có secret đúng phạm vi | Job template Check mode, sự kiện chạy và audit |

**Mẫu tổ chức nên duy trì:** Một tệp mã hóa có thể dùng ở nhiều môi trường thực thi nếu cùng dùng đúng mật khẩu Vault. Môi trường `dev`/`prod` khác nhau nên có ciphertext, Vault ID và quyền truy cập tách biệt; không nên tái sử dụng mật khẩu production để tạo sự thuận tiện cho pipeline.

## 8. Quản lý nhiều Vault ID và quy trình đổi mật khẩu

Khi có nhiều nhóm bí mật, có thể khai báo các Vault ID riêng. Ví dụ một lần chạy có nhu cầu mở các tệp mã hóa thuộc cả `dev` và `prod`:

```bash
ansible-playbook -i inventory/production/hosts.yml site.yml \
  --vault-id dev@/secure/path/dev-vault-password.txt \
  --vault-id prod@/secure/path/prod-vault-password.txt
```

Đây là minh họa cú pháp đa Vault ID; trong thực tế không nên cấp cả hai credential nếu job không cần. Ansible có thể thử các nguồn mật khẩu được cung cấp để giải mã nội dung; nhãn Vault ID hỗ trợ chọn ưu tiên, nhưng **nhãn không thay thế chính sách phân quyền**. Cần hạn chế secret được đưa vào từng job đến mức tối thiểu.

### Quy trình luân chuyển mật khẩu

1. Xác định toàn bộ tệp và chuỗi mã hóa sử dụng mật khẩu cũ, bao gồm dữ liệu trong `group_vars`, `host_vars`, role và inventory của các môi trường.
2. Chuẩn bị mật khẩu mới trong kho bí mật và kế hoạch phối hợp với CI/Controller. Kiểm soát quyền người được thực hiện thao tác.
3. Dùng `ansible-vault rekey` với khóa cũ và khóa mới theo cú pháp của phiên bản Ansible đang dùng; thao tác này **mã hóa lại ciphertext**, không tự thay đổi mật khẩu DB/API bên trong.
4. Kiểm tra có thể giải mã với credential mới và chạy kiểm thử playbook. Cập nhật secret của CI và Vault credential trên Controller vào thời điểm chuyển đổi thống nhất.
5. Thu hồi quyền sử dụng khóa cũ sau khi toàn bộ job đã chuyển, kiểm tra lịch chạy và tài liệu khôi phục.

Không đổi credential CI/Controller trước khi dữ liệu mã hóa được chuyển đổi hoặc ngược lại mà không có phương án phối hợp, vì các job đang chạy có thể không giải mã được. Với sự cố rò rỉ mật khẩu Vault, **chỉ rekey tệp là chưa đủ**: cần đánh giá các bí mật đã nằm bên trong ciphertext, và luân chuyển chính các mật khẩu API/DB nếu có nguy cơ bị giải mã.

## 9. Khắc phục sự cố theo lớp

| Triệu chứng | Khả năng gây lỗi | Cách kiểm tra an toàn |
|---|---|---|
| Ansible báo thiếu Vault secret | Chưa truyền `--vault-id` hoặc job chưa gắn Vault credential | Xác nhận cách cấp credential và phạm vi job |
| `Decryption failed` | Mật khẩu sai, Vault ID không phù hợp hoặc dữ liệu mã hóa hỏng | Kiểm tra ID, nguồn secret và tình trạng tệp; không in thử mật khẩu ra log |
| Local chạy được, CI thất bại | Secret chưa được cấp cho job, tên biến sai, runner không có file/script | Kiểm tra policy environment, tên biến, exit code của bước tạo file |
| CI chạy được nhưng Controller thất bại | Job Template thiếu Vault credential hoặc dùng credential khác | So sánh Vault Identifier và credential được gắn với ciphertext |
| Giải mã được nhưng task báo biến undefined | Inventory/group_vars không được nạp, sai nhóm hoặc sai tên biến | Kiểm tra cấu trúc inventory và tên biến, không dùng `debug` để in secret |
| Lỗi kết nối SSH/WinRM | Credential kết nối sai hoặc máy đích không sẵn sàng | Kiểm tra Machine credential và kết nối; đừng đổi mật khẩu Vault một cách ngẫu nhiên |
| Job lộ giá trị bí mật | Task/lookup/template/debug hoặc `--diff` xuất nội dung rõ | Ngừng phát tán log, xử lý sự cố, bổ sung `no_log` và kiểm soát artifact |
| Cùng repo nhưng môi trường cho kết quả khác nhau | Khác inventory, Vault credential, phiên bản collection hoặc EE | So sánh cấu hình runtime, không chỉ nội dung Git |

**Cách phân tích lỗi:** Đầu tiên xác định Ansible đã đọc được tệp mã hóa chưa. Nếu chưa có khóa hoặc giải mã thất bại, tập trung vào Vault credential/ID. Nếu giải mã được nhưng thiếu biến, xem quy tắc nạp inventory và variable precedence. Nếu task đã chạy mà không đúng trạng thái, kiểm tra module, idempotency, quyền máy đích và nội dung template — vấn đề đó không nhất thiết nằm ở Vault.

## 10. Quy tắc bảo mật khi vận hành

1. **Chỉ commit ciphertext.** Không commit password file, tệp tạm, bản giải mã, log chứa bí mật hay bản sao lưu editor; kiểm tra trạng thái Git trước commit.
2. **Giới hạn quyền giải mã.** Bảo vệ CI secrets, Vault credentials và quyền chạy job có chứa secret production; áp dụng quyền tối thiểu.
3. **Không chuyển secret qua CLI argument.** Tránh kiểu `--extra-vars 'password=...'` hay `echo ...` làm giá trị xuất hiện trong history/process/log; dùng nguồn secret được bảo vệ.
4. **Giảm dữ liệu tiết lộ trong output.** Dùng `no_log: true` cho task nhạy cảm và tránh `debug` biến mật khẩu; xem xét tác động của `--diff`.
5. **Bảo vệ máy đích.** Vault giải mã trên control node nhưng secret có thể được ghi xuống file hoặc đưa vào ứng dụng ở dạng rõ; dùng `owner`, `mode`, ACL, backup và log phù hợp.
6. **Tách môi trường và quản lý vòng đời.** Sử dụng Vault ID, mật khẩu và quyền riêng khi cần; lên lịch đổi khóa và bảo vệ kế hoạch khôi phục.
7. **Dùng phiên bản runtime kiểm soát được.** Chạy cùng phiên bản `ansible-core`, collections và execution environment đã kiểm thử để giảm lỗi khác biệt giữa local, CI và Controller.

## 11. Tình huống thực hành

### Tình huống A: Phát triển cục bộ

**Đề:** Bạn có `vault.yml` được mã hóa bằng ID `dev`. Một thành viên mới cần xem trước thay đổi cấu hình nhưng không được nhận mật khẩu production. Cần cấp gì và chạy thế nào?

**Gợi ý:** Cấp quyền repo và credential `dev` theo chính sách, dùng `--vault-id dev@prompt` với inventory dev, chạy `--syntax-check` và `--check`. Không cung cấp Vault credential `prod` nếu không có nhu cầu được phép.

### Tình huống B: CI không tương tác

**Đề:** Pipeline báo lỗi vì lệnh `--vault-id prod@prompt` yêu cầu nhập mật khẩu. Bạn sửa đường cung cấp secret như thế nào?

**Gợi ý:** Cấu hình protected CI secret, cấp vào job được phép, tạo file tạm có quyền hạn chế hoặc script đọc secret và gọi `--vault-id prod@<đường_dẫn_an_toàn>`. Không đưa mật khẩu vào repository, pipeline YAML hoặc output.

### Tình huống C: Controller giải mã thất bại

**Đề:** Local chạy thành công với `prod@prompt`, nhưng Job Template báo không giải mã được tệp Vault. Job đã kết nối được managed node. Bước kiểm tra đầu tiên là gì?

**Gợi ý:** Kiểm tra Job Template đã gắn credential loại Vault chưa, Vault Identifier có khớp `prod` không, mật khẩu được cấp có đúng không. Machine credential thành công chỉ chứng minh kết nối được máy đích.

### Tình huống D: Xử lý rò rỉ log

**Đề:** Task dùng secret được giải mã và ghi chi tiết mật khẩu vào CI log. Chỉ mã hóa lại Vault có giải quyết triệt để sự cố không?

**Gợi ý:** Không. Cần xử lý log/artifact đã lộ, đánh giá và luân chuyển secret thực (ví dụ mật khẩu DB/API) nếu bị lộ, sau đó bổ sung `no_log`, kiểm soát diffs, quyền xem log và quy trình rà soát thay đổi.

## 12. Checklist trước khi đưa vào vận hành

- [ ] Tệp chứa biến nhạy cảm thực sự đang được mã hóa; repository không có plaintext hoặc password file.
- [ ] Vault ID, vị trí tệp và tên biến khớp với inventory/playbook của môi trường.
- [ ] Local có quy trình nhập hoặc lấy mật khẩu an toàn; không cần truyền secret rõ qua command line.
- [ ] CI chỉ cấp secret cho job được phép; runner, tệp tạm, cache, log và artifact được bảo vệ.
- [ ] Job Template trên Controller/AWX đã gắn đúng Vault credential, Machine credential, inventory và execution environment.
- [ ] Task chứa dữ liệu nhạy cảm có biện pháp giảm lộ output; tệp kết quả trên host có quyền truy cập phù hợp.
- [ ] Có bước kiểm tra trước triển khai và cách xác nhận bản runtime thực tế.
- [ ] Có người chịu trách nhiệm quản lý, luân chuyển, thu hồi và khôi phục mật khẩu Vault.

**Kết luận:** Tích hợp Ansible Vault hiệu quả đòi hỏi phối hợp giữa **ciphertext trong dự án**, **nguồn cấp khóa giải mã riêng cho từng môi trường thực thi** và **quyền sử dụng được kiểm soát**. Trên máy cá nhân, người vận hành có thể dùng `prod@prompt`; trong CI, job nhận secret từ kho được phép; trên Controller/AWX, job được gắn Vault credential. Duy trì cùng cách đặt biến, kiểm thử và bảo vệ cả log lẫn máy đích sẽ giúp tự động hóa cấu hình nhiều máy nhất quán mà không phải đưa bí mật vào mã nguồn.
