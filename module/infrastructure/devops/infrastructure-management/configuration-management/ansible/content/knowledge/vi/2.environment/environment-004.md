# Kiểm tra `ansible --version` và xác định cấu hình đang sử dụng

Trong quản lý cấu hình hạ tầng bằng Ansible, cùng một inventory và playbook có thể hoạt động khác nhau giữa hai máy điều khiển (control node). Nguyên nhân thường nằm ở phiên bản `ansible-core`, môi trường Python, file `ansible.cfg` được nạp hoặc biến môi trường đang ghi đè thiết lập. Vì vậy, trước khi kết nối đến máy đích, cần xác nhận **Ansible nào đang chạy** và **cấu hình nào thực sự có hiệu lực**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Chạy `ansible --version` và giải thích các trường quan trọng trong kết quả.
- Phân biệt phiên bản `ansible-core` với phiên bản gói cộng đồng `ansible`.
- Xác định file `ansible.cfg` được Ansible lựa chọn theo thứ tự ưu tiên.
- Kiểm tra giá trị cấu hình đang có hiệu lực và nguồn của chúng bằng `ansible-config`.
- Chẩn đoán các tình huống thường gặp: sai môi trường Python, chạy từ thư mục khác, file cấu hình không được nạp và thiết lập bị ghi đè.

## 1. Xác nhận Ansible được cài đặt và đang chạy

Trên máy điều khiển Linux, macOS hoặc môi trường Linux được hỗ trợ, mở terminal và chạy:

```bash
ansible --version
```

Lệnh này **chỉ kiểm tra chương trình trên máy điều khiển**; nó không chạy playbook, không kết nối SSH và không thay đổi máy được quản lý.

Ví dụ đầu ra minh họa (đường dẫn và số phiên bản thay đổi theo máy):

```text
ansible [core 2.18.0]
  config file = /home/ops/projects/site/ansible.cfg
  configured module search path = ['/home/ops/.ansible/plugins/modules', '/usr/share/ansible/plugins/modules']
  ansible python module location = /home/ops/.venv/lib/python3.12/site-packages/ansible
  ansible collection location = /home/ops/.ansible/collections:/usr/share/ansible/collections
  executable location = /home/ops/.venv/bin/ansible
  python version = 3.12.6 (main, ...) (/home/ops/.venv/bin/python)
  jinja version = 3.1.4
  libyaml = True
```

| Dòng kết quả | Cách đọc và ý nghĩa |
| --- | --- |
| `ansible [core ...]` | Phiên bản **`ansible-core`** thực thi lệnh. Đây là thông tin cần đối chiếu với yêu cầu tương thích của playbook và collection. |
| `config file` | Đường dẫn `ansible.cfg` Ansible đã chọn, hoặc `None` nếu không chọn được file. Đây là đầu mối chính để xác định cấu hình đang dùng. |
| `configured module search path` | Các thư mục dùng để tìm module bổ sung ngoài cơ chế tra cứu module trong collection. |
| `ansible python module location` | Nơi mã Python của Ansible được cài đặt; hữu ích khi phát hiện nhiều bản cài đặt. |
| `ansible collection location` | Các thư mục gốc được tìm khi nạp collections. |
| `executable location` | Đường dẫn chương trình `ansible` được gọi; giúp xác nhận virtual environment hoặc đường dẫn cài đặt. |
| `python version` | Phiên bản và đường dẫn Python dùng để **chạy Ansible trên máy điều khiển**; không phải Python trên máy đích. |
| `jinja version`, `libyaml` | Thông tin môi trường template và hỗ trợ xử lý YAML; các dòng này có thể khác tùy phiên bản/bản cài đặt. |

**Phân biệt hai phiên bản:** `ansible --version` báo phiên bản `ansible-core`, kể cả khi bạn cài gói cộng đồng `ansible` gồm core và bộ collections. Nếu cài gói cộng đồng và có lệnh tương ứng, dùng `ansible-community --version` để xem phiên bản **gói `ansible`**. Không suy ra phiên bản gói cộng đồng chỉ từ dòng `ansible [core ...]`.

Nếu terminal báo `ansible: command not found`, kiểm tra đường dẫn lệnh và môi trường đang kích hoạt:

```bash
command -v ansible
python3 -m pip show ansible-core
```

`pip show` chỉ phản ánh các gói trong môi trường của lệnh `python3` được gọi; nếu `ansible` đến từ `pipx`, môi trường ảo khác hoặc trình quản lý gói hệ thống, hai kết quả có thể không thuộc cùng một bản cài đặt. Hãy ưu tiên đối chiếu `executable location` và `ansible python module location` trong đầu ra `ansible --version`.

## 2. Ansible tìm `ansible.cfg` ở đâu?

File `ansible.cfg` là cấu hình ở cấp chương trình, thông thường theo định dạng INI với các nhóm như `[defaults]`, `[privilege_escalation]` hoặc `[ssh_connection]`.

Ansible tìm file theo thứ tự dưới đây và **chỉ nạp file đầu tiên phù hợp**; nó không gộp nội dung của nhiều `ansible.cfg`:

| Ưu tiên | Vị trí | Trường hợp thường dùng |
| --- | --- | --- |
| 1 (cao nhất) | Đường dẫn do biến môi trường `ANSIBLE_CONFIG` chỉ định | Chọn tường minh một file cho phiên làm việc hoặc một lệnh. |
| 2 | `./ansible.cfg` trong **thư mục làm việc hiện tại** | Đặt cấu hình riêng cho dự án. |
| 3 | `~/.ansible.cfg` trong thư mục home của người dùng | Cấu hình mặc định của cá nhân. |
| 4 | `/etc/ansible/ansible.cfg` | Cấu hình chung của hệ thống. |

Ví dụ cấu trúc dự án:

```text
site-automation/
├── ansible.cfg
├── inventory/
│   └── hosts.ini
├── playbooks/
│   └── deploy.yml
└── roles/
```

Khi đứng trong `site-automation/` và chạy `ansible --version`, dòng `config file` có thể là `.../site-automation/ansible.cfg`. Nếu chuyển sang thư mục khác rồi gọi `ansible-playbook /duong-dan/site-automation/playbooks/deploy.yml`, Ansible **không tự động lấy `ansible.cfg` cạnh playbook**. Việc tìm file cấu hình vẫn phụ thuộc vào thư mục làm việc và `ANSIBLE_CONFIG` tại thời điểm gọi lệnh.

> **Lưu ý an toàn:** Vì nguy cơ nạp cấu hình do người khác ghi, Ansible không tự động sử dụng `ansible.cfg` trong thư mục làm việc có quyền ghi cho mọi người (*world-writable*). Điều này có thể gặp ở một số thư mục chia sẻ hoặc mount trong WSL. Nên sửa quyền truy cập của thư mục dự án thay vì bỏ qua cảnh báo này.

Muốn chọn tường minh file cấu hình khi chạy từ nơi khác, có thể đặt biến môi trường trong cùng lệnh:

```bash
ANSIBLE_CONFIG=/home/ops/projects/site/ansible.cfg ansible --version
ANSIBLE_CONFIG=/home/ops/projects/site/ansible.cfg ansible-config dump --only-changed
```

Nếu muốn giữ cho cả phiên shell Bash/Zsh:

```bash
export ANSIBLE_CONFIG=/home/ops/projects/site/ansible.cfg
ansible --version
unset ANSIBLE_CONFIG
```

Thay đường dẫn minh họa bằng đường dẫn thực tế. Giá trị `ANSIBLE_CONFIG` tác động đến **việc chọn file**, còn các biến khác như `ANSIBLE_FORKS` có thể ghi đè **một giá trị cấu hình cụ thể** bên trong file đã chọn.

## 3. Xác định cấu hình đang có hiệu lực

`ansible --version` cho biết file nào được chọn nhưng **chưa cho biết toàn bộ giá trị cuối cùng**. Một số thiết lập có thể đến từ biến môi trường hoặc được một lệnh, playbook hay biến Ansible ghi đè. Dùng công cụ đi kèm:

```bash
# Liệt kê toàn bộ giá trị cấu hình mà công cụ có thể báo cáo.
ansible-config dump

# Chỉ hiện các giá trị khác giá trị mặc định.
ansible-config dump --only-changed

# Xem nội dung file ansible.cfg đang được chọn.
ansible-config view

# Xem danh sách tùy chọn, kiểu dữ liệu và cách cấu hình.
ansible-config list
```

Ví dụ đầu ra *minh họa* của `ansible-config dump --only-changed`:

```text
DEFAULT_FORKS(/home/ops/projects/site/ansible.cfg) = 7
DEFAULT_HOST_LIST(/home/ops/projects/site/ansible.cfg) = ['/home/ops/projects/site/inventory/hosts.ini']
```

Trong định dạng đầu ra này, phần nằm trong dấu ngoặc cho biết **nguồn của giá trị** (ví dụ đường dẫn file hoặc biến môi trường); phần sau dấu `=` là giá trị hiệu lực theo phạm vi mà `ansible-config` kiểm tra. Các tên mục, nguồn và đường dẫn được in ra có thể khác nhau theo phiên bản và môi trường.

| Lệnh | Trả lời câu hỏi gì? | Giới hạn cần nhớ |
| --- | --- | --- |
| `ansible --version` | Ansible/Python nào chạy và file cấu hình nào được chọn? | Không liệt kê từng thiết lập hiệu lực. |
| `ansible-config view` | File cấu hình được chọn ghi những gì? | Không hiển thị giá trị bị biến môi trường ghi đè. |
| `ansible-config dump --only-changed` | Thiết lập nào khác mặc định và đến từ nguồn nào? | Không hiện các mục vẫn dùng mặc định; không đại diện cho mọi biến ở cấp host/playbook. |
| `ansible-config dump` | Các giá trị cấu hình mà công cụ biết hiện là gì? | Đầu ra dài; nên lọc theo mục cần điều tra. |
| `ansible-config list` | Một tùy chọn được khai báo và có thể thiết lập ra sao? | Là tài liệu tra cứu, không phải thông báo giá trị đang chạy. |

Khi cần đối chiếu riêng với một file, có thể dùng `-c` **trên lệnh `ansible-config`**:

```bash
ansible-config dump -c /home/ops/projects/site/ansible.cfg --only-changed
ansible-config view -c /home/ops/projects/site/ansible.cfg
```

`-c` ở đây là cờ của **`ansible-config` để xem cấu hình**, không có nghĩa các lệnh `ansible` hay `ansible-playbook` chạy sau đó sẽ tự sử dụng file ấy. Đừng áp dụng máy móc `-c` cho `ansible`: ở lệnh đó, `-c` mang nghĩa chọn loại kết nối (*connection*).

### 3.1. Hiểu đúng thứ tự ghi đè

Với các **thiết lập cấu hình**, biến môi trường `ANSIBLE_*` tương ứng thường ưu tiên hơn giá trị trong `ansible.cfg`. Khi một hành vi có thể được chỉ định ở nhiều cấp, Ansible còn xét tùy chọn dòng lệnh, từ khóa playbook và biến; một số biến host/group hoặc biến `-e` có thể quyết định kết quả cuối cùng. Vì vậy, đừng cho rằng `inventory = ...` hoặc `remote_user = ...` trong `ansible.cfg` luôn là giá trị sẽ được dùng trong mọi lần thực thi.

Ví dụ:

```ini
# ansible.cfg
[defaults]
forks = 7
inventory = ./inventory/hosts.ini
```

```bash
# Kiểm tra các thiết lập của dự án.
ansible-config dump --only-changed

# Chỉ ghi đè số tiến trình song song cho lần gọi lệnh này.
ANSIBLE_FORKS=10 ansible-config dump --only-changed
```

Trong lần gọi thứ hai, giá trị `DEFAULT_FORKS` có thể hiển thị nguồn `env: ANSIBLE_FORKS` và giá trị `10`, dù `ansible.cfg` vẫn ghi `forks = 7`. Nếu sau đó gọi `ansible-playbook -f 20 ...`, tùy chọn dòng lệnh `-f` sẽ có tác dụng đối với số forks của lần chạy đó. Lưu ý `ansible-config` kiểm tra thiết lập cấu hình; để điều tra hành vi cuối cùng của một playbook, vẫn cần xét các tùy chọn và biến được truyền khi thực thi.

### 3.2. Chú ý đường dẫn tương đối

Với nhiều tùy chọn kiểu đường dẫn, Ansible giải đường dẫn tương đối dựa trên thư mục chứa **file cấu hình được chọn**, không nhất thiết dựa trên thư mục đang đứng. Vì vậy, đặt `inventory = ./inventory/hosts.ini` trong `site-automation/ansible.cfg` giúp trỏ tới inventory của dự án kể cả khi file cấu hình được chọn từ thư mục khác. Luôn dùng `ansible-config dump --only-changed` để xác nhận đường dẫn đã được diễn giải trên môi trường thực tế.

## 4. Thực hành: quan sát file cấu hình và biến môi trường

Thí nghiệm sau chỉ thao tác trên máy điều khiển; không cần tạo máy đích hay kết nối SSH. Các lệnh giả định shell Bash/Zsh và Ansible đã cài đặt.

**Bước 1 — Tạo một thư mục thực hành riêng.**

```bash
mkdir -p ~/ansible-config-lab
cd ~/ansible-config-lab

cat > ansible.cfg <<'EOF'
[defaults]
inventory = ./hosts.ini
forks = 7
EOF

cat > hosts.ini <<'EOF'
[lab]
localhost ansible_connection=local
EOF
```

**Bước 2 — Xác định file đang được chọn và giá trị của nó.**

```bash
pwd
ansible --version
ansible-config view
ansible-config dump --only-changed
```

Kỳ vọng:

1. `config file` trỏ tới `~/ansible-config-lab/ansible.cfg` (đường dẫn thực thường được mở rộng từ `~`).
2. `ansible-config view` hiển thị hai khai báo `inventory` và `forks`.
3. `ansible-config dump --only-changed` cho thấy các thiết lập tương ứng, thường có tên `DEFAULT_HOST_LIST` và `DEFAULT_FORKS`, cùng nguồn gốc từ file cấu hình.

**Bước 3 — Kiểm tra ưu tiên của biến môi trường.**

```bash
ANSIBLE_FORKS=10 ansible-config dump --only-changed
ansible-config dump --only-changed
```

Ở lệnh đầu, `DEFAULT_FORKS` có giá trị `10`; ở lệnh sau, giá trị quay về `7` vì cách gán `ANSIBLE_FORKS=10` chỉ áp dụng cho **một lệnh**. Điều này giúp tách bạch lỗi do shell/CI thiết lập biến môi trường với nội dung trong `ansible.cfg`.

**Bước 4 — Quan sát ảnh hưởng của thư mục làm việc.**

```bash
cd ~
ansible --version
ANSIBLE_CONFIG="$HOME/ansible-config-lab/ansible.cfg" ansible --version
```

Lần gọi đầu không còn mặc định tìm `ansible.cfg` trong thư mục thực hành; Ansible có thể chọn `~/.ansible.cfg`, `/etc/ansible/ansible.cfg` hoặc báo `None`, tùy máy. Lần gọi sau chọn file thực hành bằng `ANSIBLE_CONFIG`. Nếu môi trường đã có `ANSIBLE_CONFIG` được export từ trước, hãy kiểm tra và bỏ thiết lập đó khi muốn thử đúng cơ chế tìm kiếm mặc định:

```bash
printf 'ANSIBLE_CONFIG=%s\n' "${ANSIBLE_CONFIG:-<chua-dat>}"
# Chỉ chạy unset nếu muốn bỏ cấu hình đã export trong shell này.
unset ANSIBLE_CONFIG
```

## 5. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xác minh và xử lý |
| --- | --- | --- |
| `ansible: command not found` | Chưa cài đặt, chưa kích hoạt môi trường ảo hoặc `PATH` chưa chứa lệnh. | Kiểm tra `command -v ansible`, môi trường Python và phương thức cài đặt. |
| Phiên bản Ansible khác giữa các terminal | Mỗi terminal đang dùng môi trường ảo, `pipx` hoặc `PATH` khác nhau. | So sánh `executable location`, `python version` và `ansible python module location`. |
| `config file = None` | Không có file phù hợp được tìm thấy hoặc file tại vị trí mong đợi không được chọn. | Kiểm tra `pwd`, `ANSIBLE_CONFIG`, tên file, quyền đọc và thứ tự tìm kiếm. `None` không có nghĩa Ansible không có giá trị mặc định. |
| Ansible nạp `ansible.cfg` “sai” | Chạy lệnh từ thư mục khác, tồn tại `ANSIBLE_CONFIG`, hoặc có file ở vị trí ưu tiên hơn. | Chạy `pwd`, `ansible --version`, kiểm tra biến `ANSIBLE_CONFIG`; chọn tường minh file dự án khi cần. |
| Có `./ansible.cfg` nhưng không được nạp | Thư mục làm việc có quyền ghi cho mọi người (*world-writable*). | Kiểm tra quyền thư mục, sửa quyền hoặc mount phù hợp rồi chạy lại. |
| File ghi một giá trị nhưng Ansible dùng giá trị khác | Biến môi trường hoặc tham số/thông tin ở cấp thực thi ghi đè; cũng có thể hiểu sai đường dẫn tương đối. | So sánh `ansible-config view` với `ansible-config dump --only-changed`, kiểm tra tham số CLI và biến của playbook/inventory. |
| `--only-changed` không in mục mong đợi | Mục vẫn là mặc định hoặc bạn đang xem cấu hình khác dự kiến. | Chạy `ansible --version`, rồi `ansible-config dump` và lọc theo tên cấu hình cần xem. |

Khi thu thập bằng chứng cho một lần chạy tự động hóa (CI/CD hoặc vận hành nhiều máy), nên lưu **kết quả `ansible --version`**, **đường dẫn cấu hình đã chọn** và **các mục liên quan trong `ansible-config dump --only-changed`**. Không đưa mật khẩu, token hoặc nội dung nhạy cảm từ môi trường và cấu hình vào log công khai; các giá trị bí mật của Ansible nên được quản lý theo cơ chế phù hợp như Ansible Vault.

## 6. Tự kiểm tra kiến thức

1. Tại sao hai người cùng chạy `ansible-playbook` từ một repository vẫn có thể nạp hai file `ansible.cfg` khác nhau?
2. Nếu `ansible --version` hiển thị `config file = None`, Ansible còn có thể dùng giá trị mặc định và biến môi trường hay không?
3. Bạn nên dùng lệnh nào để xác định `forks` hiện tại được lấy từ file hay từ `ANSIBLE_FORKS`?
4. Vì sao `ansible-config view` không đủ để kết luận inventory hoặc tài khoản SSH cuối cùng sẽ dùng khi chạy playbook?

**Gợi ý trả lời:** (1) Khác thư mục làm việc, biến `ANSIBLE_CONFIG` hoặc file ưu tiên hơn; (2) Có; (3) `ansible-config dump --only-changed` (hoặc `dump` nếu cần xem mặc định); (4) Vì biến môi trường, tùy chọn dòng lệnh và biến/từ khóa trong playbook hoặc inventory còn có thể thay đổi hành vi.

## Tài liệu tham khảo

- [Ansible — Installing Ansible: Confirming your installation](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html)
- [Ansible — Configuration Settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — `ansible-config` CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-config.html)
