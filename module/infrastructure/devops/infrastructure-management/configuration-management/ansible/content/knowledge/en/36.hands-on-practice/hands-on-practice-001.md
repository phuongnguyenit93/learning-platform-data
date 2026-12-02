# Dựng phòng lab với control node và nhiều máy Linux được quản lý bằng Ansible

Một trong những cách học Ansible hiệu quả nhất là **tự xây dựng một phòng lab có nhiều máy**, sau đó chạy cùng một playbook lên những nhóm máy khác nhau. Khi ấy, các khái niệm `inventory`, `ansible_user`, SSH keys, `become`, `gather_facts`, `group_vars`, `host_vars`, `--limit`, `--check` và idempotence không còn chỉ là định nghĩa: bạn có thể nhìn thấy tác động thực tế trên từng host.

Bài thực hành này thuộc chương **Thực hành** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Mục tiêu của module là làm chủ tự động hóa cấu hình hạ tầng bằng Ansible qua inventory, kết nối, playbook, module và biến Jinja2; học tổ chức roles, collections, bảo vệ bí mật với Vault, kiểm tra thay đổi trước khi chạy và vận hành nhiều máy nhất quán. Phòng lab dưới đây tạo nền tảng để thực hành tất cả những kỹ năng ấy trong một mạng nhỏ **không phụ thuộc vào production**.

Chúng ta sẽ dùng **bốn máy ảo Ubuntu Server**: một `control node` cài Ansible và ba `managed nodes` chạy Linux. Kết quả cuối cùng: Ansible từ control node kết nối được tới cả ba máy qua SSH, áp dụng cấu hình nền giống nhau, cài Nginx cho đúng hai máy web, kiểm tra HTTP, rồi chạy lại để quan sát tính **idempotent**.

> **Phạm vi an toàn:** Bài dành cho máy ảo trong mạng lab cô lập, không hướng dẫn thay đổi server thực đang phục vụ người dùng. Địa chỉ, username, phiên bản OS và ví dụ quyền sudo cần điều chỉnh theo máy lab của bạn. Nếu host có ít RAM, có thể bắt đầu với control node + hai managed nodes, sau đó thêm node thứ ba.

## 1. Mục tiêu và tiêu chí hoàn thành

Sau khi hoàn thành, bạn có thể:

1. Phân biệt nhiệm vụ của `control node`, `managed node`, `inventory` và `connection plugin`.
2. Dựng mạng ảo có **NAT để tải gói** và **host-only network để quản trị SSH**, không mở port quản trị ra Internet.
3. Tạo SSH key riêng cho lab, cấp public key cho từng managed node và kiểm tra host key của máy đích.
4. Cài `ansible-core` trong Python virtual environment trên control node, không cần cài Ansible lên từng managed node.
5. Tạo inventory YAML gồm nhóm `web` và `db`, đồng thời dùng `group_vars` và `host_vars`.
6. Chạy `ansible-inventory`, `ansible.builtin.ping` và ad-hoc commands để xác minh khả năng kết nối.
7. Viết playbook sử dụng `apt`, `file`, `copy`, `template`, `service`, `uri`, `stat` và `assert`.
8. Chạy playbook trên một canary, mở rộng sang nhiều host có kiểm soát, xác minh HTTP từ control node.
9. So sánh `--syntax-check`, `--check --diff`, apply thật và lần chạy lại để thấy idempotence.
10. Chẩn đoán lỗi mạng, host keys, Python, sudo/become, inventory và thiếu dependency.
11. Giữ bí mật và quyền quản trị an toàn; biết cách reset phòng lab bằng snapshot.

### Bảng tiêu chí kiểm tra cuối bài

| Hạng mục | Kết quả mong đợi |
|---|---|
| Kết nối | Control node SSH được tới `web01`, `web02` và `db01` qua mạng lab |
| Inventory | `ansible-inventory --graph` hiển thị 2 máy trong `web`, 1 máy trong `db` |
| Ansible ping | Cả ba host trả `"ping": "pong"` |
| Cấu hình nền | Cả ba máy có file `/etc/ansible-lab/node.conf` đúng nội dung và mode `0644` |
| Phân nhóm | Chỉ `web01` và `web02` cài/chạy Nginx từ playbook web |
| HTTP | `http://192.168.56.21/` và `http://192.168.56.22/` trả trang của lab |
| Tính lặp lại | Chạy lại không làm task quản lý trạng thái tiếp tục báo `changed` vô cớ |
| An toàn | Không lưu mật khẩu SSH/sudo plaintext vào inventory hay Git |
| Khôi phục | Có snapshot để quay về trạng thái trước thực hành |

## 2. Kiến trúc phòng lab

### 2.1. Vai trò bốn máy

| Máy ảo | Vai trò | IP mạng host-only | Người dùng | Công việc |
|---|---|---|---|---|
| `ansctl` | Control node | `192.168.56.10` | `student` | Cài Ansible, giữ project/inventory, mở SSH |
| `web01` | Managed node / web | `192.168.56.21` | `ops` | Cấu hình nền và trang Nginx thứ nhất |
| `web02` | Managed node / web | `192.168.56.22` | `ops` | Cấu hình nền và trang Nginx thứ hai |
| `db01` | Managed node / nhóm db | `192.168.56.23` | `ops` | Cấu hình nền; **không** cài database thật |

Địa chỉ `192.168.56.0/24` được chọn làm ví dụ mạng riêng dễ nhớ, không được bảo đảm chưa trùng với VPN/LAN của bạn. Nếu bị trùng, chọn một subnet RFC1918 khác và **thay đồng bộ tất cả địa chỉ** trong bài. Đặc biệt, `db01` chỉ mô phỏng **nhóm máy database** để luyện targeting; chúng ta không triển khai PostgreSQL/MySQL ở bài đầu tiên.

### 2.2. Hai interface mạng cho mỗi máy

~~~mermaid
flowchart TB
    I["Internet / package repositories"] --> N["NAT do hypervisor quản lý"]
    N --> C["ansctl<br/>Control node<br/>192.168.56.10"]
    N --> W1["web01<br/>192.168.56.21"]
    N --> W2["web02<br/>192.168.56.22"]
    N --> D["db01<br/>192.168.56.23"]
    C <-->|"SSH trên host-only"| H["Host-only network<br/>192.168.56.0/24"]
    H --- W1
    H --- W2
    H --- D
~~~

**NAT adapter** trên mỗi VM dùng để cập nhật hệ điều hành và tải Python/Ansible/Nginx từ nguồn đáng tin cậy. **Host-only adapter** dùng cho SSH và HTTP giữa các VM với control node; nó không tạo đường vào trực tiếp từ Internet. Hầu hết hypervisor cho phép host OS truy cập host-only network để debug, nhưng điều này không đồng nghĩa mạng được cô lập hoàn toàn khỏi máy host. Hãy vẫn dùng firewall và quyền SSH phù hợp.

Trong VirtualBox, một cấu hình phổ biến:

- **Adapter 1 — NAT:** lấy địa chỉ DHCP riêng từ engine NAT của VM; có default route đi ra ngoài.
- **Adapter 2 — Host-only Adapter:** kết nối tới mạng host-only do hypervisor quản lý, dùng IP tĩnh trong ví dụ.
- Không chọn **Bridged Adapter** nếu mục tiêu là chỉ thực hành trong lab cô lập; bridged có thể đưa VM lên LAN thật.
- Không tạo gateway/default route mới qua host-only adapter; để đường đi Internet thuộc NAT adapter.

Tên card mạng thực tế **không cố định**. Trên VirtualBox/Ubuntu thường thấy `enp0s3` cho NAT và `enp0s8` cho host-only, nhưng hãy xác minh thay vì sao chép máy móc.

### 2.3. Máy host cần tài nguyên gì?

Ví dụ phân bổ, không phải yêu cầu cứng:

| Thành phần | RAM tham khảo | vCPU | Ổ đĩa ảo |
|---|---:|---:|---:|
| `ansctl` | 2 GiB | 2 | 20 GiB |
| `web01` | 1–1,5 GiB | 1 | 12–16 GiB |
| `web02` | 1–1,5 GiB | 1 | 12–16 GiB |
| `db01` | 1 GiB | 1 | 12–16 GiB |

Máy host nên còn đủ RAM cho cả hệ điều hành của mình và VMs; khoảng **8–12 GiB RAM khả dụng** cho lab là mức thoải mái hơn, nhưng có thể giảm số VM. Disk theo kiểu dynamically allocated giúp tiết kiệm dung lượng vật lý ban đầu; vẫn cần chừa chỗ cho cập nhật gói và snapshot.

## 3. Chuẩn bị công cụ và nguyên tắc an toàn

Bạn cần:

- Máy host hỗ trợ ảo hóa và **VirtualBox, VMware Workstation/Player, KVM/libvirt hoặc hypervisor tương đương**.
- ISO Ubuntu Server **24.04 LTS** cho các VM, hoặc một bản Linux được Ansible hỗ trợ. Bài dùng Ubuntu và `apt`; nếu đổi sang Rocky/Alma/Fedora cần thay bước package manager, network configuration và một số tên dịch vụ.
- Truy cập console của VM trước khi chỉnh SSH/network.
- Internet **chỉ để** cài package và cập nhật; nếu môi trường offline, dùng mirror và image được phê duyệt.
- Quyền thao tác trên **các VM do bạn tạo**, không dùng username/key đang quản lý production.

Trước khi bắt đầu, đặt tên nhóm snapshot như `fresh-ubuntu-before-ansible`. Nên có snapshot của toàn bộ các VM trước khi chạy playbook thay đổi trạng thái. Snapshot là biện pháp lab; **không phải backup production** hay thay thế rollback đã được kiểm thử.

### Lưu ý về credential

Bài dùng username `ops` trên các managed nodes và `student` trên control node. Trong lúc cài OS, hãy tự tạo **mật khẩu lab riêng**, tuyệt đối không dùng mật khẩu công ty. Chúng ta sẽ chuyển sang SSH public key để automation không cần nhét mật khẩu SSH vào inventory. Sudo vẫn có thể cần mật khẩu qua `--ask-become-pass` (viết tắt `-K`).

## 4. Bước 1 — Tạo bốn máy ảo Linux

Mở hypervisor và tạo bốn VM Ubuntu Server. Đặt hostname khi cài OS:

~~~text
ansctl
web01
web02
db01
~~~

Tại bước tạo user:

- Trên `ansctl`: tạo user `student`.
- Trên ba managed nodes: tạo user `ops`, được phép sudo theo cách cài Ubuntu Server thông thường.
- Không kích hoạt remote root login.
- Không gắn cloud credential hoặc máy thật vào VM lab.

Với **Ubuntu Server Installer**, có thể chọn cài OpenSSH Server ngay khi setup ba managed nodes. Nếu bỏ qua, sẽ cài ở bước tiếp theo.

### Kiểm tra tên máy và card mạng

Trên **console của từng VM**:

~~~bash
hostnamectl
ip -br link
ip -br address
ip route
~~~

Ví dụ output thường thấy:

~~~text
lo        UNKNOWN   127.0.0.1/8
enp0s3    UP        10.0.2.15/24        # NAT, địa chỉ có thể giống nhau trong VM NAT riêng biệt
enp0s8    UP        ...                 # Host-only
~~~

Không sao chép output làm cấu hình. **Ghi lại interface nào là NAT và interface nào là host-only** trong máy của bạn. Dùng giao diện hypervisor để đối chiếu MAC address nếu khó phân biệt.

### Cách kiểm tra nhanh đường Internet

~~~bash
ip route
getent hosts archive.ubuntu.com
~~~

Nếu NAT không hoạt động, hãy sửa ở hypervisor trước. Không thay default gateway chỉ vì host-only chưa có IP.

## 5. Bước 2 — Đặt địa chỉ IP trên host-only network

Ubuntu Server thường dùng **Netplan**. Mục tiêu là giữ NAT adapter hiện có và chỉ cấu hình host-only adapter, ví dụ `enp0s8`.

**Trước khi chỉnh:** đọc các file Netplan đang được máy cài Ubuntu tạo và kiểm tra có file nào đang quản lý `enp0s8` không:

~~~bash
ls -l /etc/netplan/
sudo netplan get
ip -br address
~~~

Nếu `enp0s8` đã được quản lý trong file của installer/cloud-init hoặc network renderer khác, hãy điều chỉnh **cấu hình hiện có** một cách có kiểm soát; không ghi hai định nghĩa mâu thuẫn cùng interface. Các lệnh sau là một ví dụ cho máy mà host-only adapter **chưa có cấu hình tĩnh**.

### Trên `ansctl`

Giả sử tên host-only interface đúng là `enp0s8`:

~~~yaml
# /etc/netplan/90-ansible-lab.yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp0s8:
      dhcp4: false
      dhcp6: false
      addresses:
        - 192.168.56.10/24
~~~

### Trên `web01`

~~~yaml
# /etc/netplan/90-ansible-lab.yaml
network:
  version: 2
  renderer: networkd
  ethernets:
    enp0s8:
      dhcp4: false
      dhcp6: false
      addresses:
        - 192.168.56.21/24
~~~

Hai máy còn lại dùng cùng cấu trúc với địa chỉ:

- `web02`: `192.168.56.22/24`
- `db01`: `192.168.56.23/24`

Đây là các ví dụ **nội dung file cần tạo bên trong VM** trong quá trình học, không phải các file của repository nội dung bài học.

### Áp dụng một cách an toàn từ console

Lưu cấu hình trên từng VM bằng editor của bạn, sau đó:

~~~bash
sudo chmod 600 /etc/netplan/90-ansible-lab.yaml
sudo netplan generate
sudo netplan try
~~~

`netplan try` cho phép thử cấu hình có khả năng quay về nếu người dùng không xác nhận trong thời gian chờ. Hãy **xác nhận qua console VM**; không xem đây là phương án rollback tuyệt đối khi có cấu hình network phức tạp. Sau khi xác nhận:

~~~bash
ip -br address
ip route
~~~

Nếu `netplan try` đã xác nhận và áp dụng thành công thì không cần lặp `netplan apply`. Trường hợp khác, `sudo netplan apply` là lệnh áp dụng cấu hình sau khi đã kiểm tra. Không sửa network qua phiên SSH duy nhất mà chưa có console/OOB, vì có thể mất chính đường quản trị.

### Kiểm tra mạng giữa các VM

Từ `ansctl`:

~~~bash
ping -c 3 192.168.56.21
ping -c 3 192.168.56.22
ping -c 3 192.168.56.23
~~~

**Ping ICMP thành công không đồng nghĩa SSH hoạt động.** Nếu ping thất bại, kiểm tra IP, mask, host-only network name, trạng thái adapter và firewall. Nếu IP của host-only bị trùng với DHCP scope trên hypervisor, hãy tắt DHCP của **mạng host-only lab** hoặc chọn dải IP tĩnh ngoài scope để tránh xung đột; không tắt DHCP trên toàn bộ mạng host.

## 6. Bước 3 — Chuẩn bị managed nodes cho Ansible

Trên **`web01`, `web02` và `db01`**, đăng nhập bằng user `ops` qua console và chạy:

~~~bash
sudo apt update
sudo apt install -y openssh-server python3 python3-apt sudo
sudo systemctl enable --now ssh

# Kiểm tra sshd đang hoạt động
sudo systemctl status ssh --no-pager

# Kiểm tra user được phép dùng sudo
id
sudo -l
~~~

Đây là lệnh dành cho Ubuntu/Debian. `sudo -l` có thể yêu cầu mật khẩu và hiển thị chính sách sudo hiện có. Nếu `ops` không có quyền sudo, sửa cấu hình qua **console và user admin của VM**, không tự thêm quyền root bất kỳ chỉ để playbook chạy.

### Vì sao managed nodes không cần cài Ansible?

Với mô hình phổ biến:

- **`ansctl`:** có `ansible-core`, inventory, playbooks và SSH client.
- **`web01`, `web02`, `db01`:** có SSH server, Python tương thích và các OS libraries mà module cần.
- Ansible dùng kết nối SSH để chuyển và chạy module trên managed node; không cần một Ansible agent daemon chạy thường trực ở đó.

Một số module có yêu cầu riêng như `python3-apt` cho `ansible.builtin.apt`. Python interpreter và version trên managed nodes phải tương thích với `ansible-core` đang sử dụng.

### Firewall trong lab

Nếu UFW đang được bật:

~~~bash
sudo ufw status verbose
~~~

Chỉ cho phép SSH từ control node trên host-only interface theo chính sách. Ví dụ quy tắc:

~~~bash
# Minh họa trên managed node, chỉ nếu UFW đang được quản lý đúng.
sudo ufw allow from 192.168.56.10 to any port 22 proto tcp
~~~

**Không bật UFW hoặc xóa rule hiện có bằng tay nếu chưa đánh giá đường console/SSH.** Nếu sau này chạy Nginx và muốn kiểm tra HTTP từ `ansctl`, cũng cần cho phép port 80 từ IP `192.168.56.10` hoặc dải lab phù hợp. Không mở SSH/Nginx công khai lên Internet để xử lý lỗi kết nối trong lab.

## 7. Bước 4 — Tạo SSH key và phân phối public key

Trên **`ansctl`**, đăng nhập user `student`. Tạo key **riêng dành cho lab**:

~~~bash
mkdir -p "$HOME/.ssh"
chmod 700 "$HOME/.ssh"

ssh-keygen -t ed25519 \
  -f "$HOME/.ssh/id_ed25519_ansible_lab" \
  -C "ansible-lab"
~~~

Lệnh sẽ hỏi passphrase. Khuyến nghị **đặt passphrase** và sử dụng `ssh-agent`; đây là cách thực hành tốt hơn việc có private key không bảo vệ. Hai file được tạo:

- `~/.ssh/id_ed25519_ansible_lab`: **private key**; không chia sẻ, không commit vào Git.
- `~/.ssh/id_ed25519_ansible_lab.pub`: public key; có thể phân phối tới account `ops` trên các managed nodes.

### Dùng ssh-agent

~~~bash
eval "$(ssh-agent -s)"
ssh-add "$HOME/.ssh/id_ed25519_ansible_lab"
ssh-add -l
~~~

Nếu `ssh-agent` đã được desktop/session cung cấp, không nhất thiết phải khởi chạy agent mới. Passphrase chỉ được nhập để nạp private key vào agent; không ghi passphrase trong file inventory.

### Thêm public key lên ba managed nodes

~~~bash
ssh-copy-id -i "$HOME/.ssh/id_ed25519_ansible_lab.pub" ops@192.168.56.21
ssh-copy-id -i "$HOME/.ssh/id_ed25519_ansible_lab.pub" ops@192.168.56.22
ssh-copy-id -i "$HOME/.ssh/id_ed25519_ansible_lab.pub" ops@192.168.56.23
~~~

`ssh-copy-id` có thể yêu cầu mật khẩu `ops` của từng VM ở lần đầu. Nó thêm public key vào `~ops/.ssh/authorized_keys`; không chuyển private key.

**Xác minh SSH host key** ở lần kết nối đầu bằng fingerprint từ console của đúng VM, thay vì chấp nhận host key bất kỳ. Sau đó thử:

~~~bash
ssh -i "$HOME/.ssh/id_ed25519_ansible_lab" \
  -o IdentitiesOnly=yes \
  ops@192.168.56.21 'hostname && id -un && python3 --version'

ssh -i "$HOME/.ssh/id_ed25519_ansible_lab" \
  -o IdentitiesOnly=yes \
  ops@192.168.56.22 'hostname && id -un && python3 --version'

ssh -i "$HOME/.ssh/id_ed25519_ansible_lab" \
  -o IdentitiesOnly=yes \
  ops@192.168.56.23 'hostname && id -un && python3 --version'
~~~

Kỳ vọng `hostname` khớp máy đích và `id -un` trả `ops`. Nếu SSH không vào được, **chưa chuyển sang Ansible**: cần xử lý network, sshd, authorized_keys, quyền `~/.ssh` hoặc host key trước.

### Không tắt kiểm tra host key cho tiện

Tránh:

~~~text
StrictHostKeyChecking=no
ANSIBLE_HOST_KEY_CHECKING=False
~~~

Những tùy chọn này làm mất một lớp bảo vệ trước kết nối nhầm host hoặc một host khác giả mạo. Với VM được tạo lại và host key thay đổi, **đối chiếu fingerprint mới qua console** rồi cập nhật mục cũ trong `known_hosts`; không xóa toàn bộ known_hosts một cách mù quáng.

## 8. Bước 5 — Cài Ansible trên control node

Chỉ chạy trên **`ansctl`**, dưới user `student`:

~~~bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip openssh-client git

mkdir -p "$HOME/ansible-lab"
cd "$HOME/ansible-lab"

python3 -m venv .venv
source .venv/bin/activate

python -m pip install --upgrade pip
python -m pip install ansible-core

ansible --version
ansible-playbook --version
python --version
~~~

Việc dùng Python virtual environment giúp không trộn các thư viện của Ansible với Python của hệ điều hành. Các lệnh `ansible` bên dưới giả định bạn vẫn ở trong `~/ansible-lab` và `.venv` đã được kích hoạt.

Bản `ansible-core` do PyPI chọn có thể thay đổi theo thời điểm và hỗ trợ Python. Trong dự án cần kết quả tái lập, hãy **ghim phiên bản Ansible đã kiểm thử**, quản lý dependency lock và ghi version vào release; trong bài lab đầu tiên có thể cài bản tương thích rồi ghi lại kết quả `ansible --version`.

**Không cần cài** `ansible-core` trên `web01`, `web02`, `db01`. Khi chạy Ansible từ macOS/Windows, có thể dùng Linux VM/WSL hoặc Ansible Execution Environment; bài này dùng Ubuntu control node để cùng một cú pháp trên mọi bước.

### Phân biệt `ansible-core` và package `ansible`

`ansible-core` chứa engine và các module `ansible.builtin.*` phổ biến. Package cộng đồng `ansible` thường phân phối thêm nhiều collections. Các ví dụ trong bài chỉ dùng `ansible.builtin.*` nên **không đòi hỏi** cài toàn bộ community collections. Khi mở rộng sang Windows, network device hoặc collections bên ngoài, quản lý `requirements.yml` và phiên bản tương thích riêng.

## 9. Bước 6 — Tạo cấu trúc project Ansible

Trong `~/ansible-lab` của control node:

~~~bash
mkdir -p inventory/group_vars inventory/host_vars
mkdir -p playbooks/templates

# Chỉ để xem cấu trúc folder khi cần
find . -maxdepth 3 -type d -not -path './.venv*' | sort
~~~

Cấu trúc cuối cùng:

~~~text
ansible-lab/
├── .venv/                         # Venv ở control node, không commit Git
├── ansible.cfg
├── inventory/
│   ├── hosts.yml
│   ├── group_vars/
│   │   ├── all.yml
│   │   └── web.yml
│   └── host_vars/
│       ├── web01.yml
│       └── web02.yml
└── playbooks/
    ├── baseline.yml
    ├── web.yml
    └── templates/
        └── index.html.j2
~~~

**Vì sao đặt `group_vars` và `host_vars` cạnh `inventory/hosts.yml`?** Ansible tự tìm variables theo nhóm/host ở những vị trí liên quan inventory hoặc playbook. Đặt chúng trong **thư mục inventory** khiến phạm vi khám phá rõ ràng khi chạy các lệnh `ansible-inventory`, ad-hoc `ansible` và playbook từ các thư mục khác nhau.

Khi dùng Git, tạo `.gitignore` để bỏ qua `.venv/`, cache, logs và các credential lab. Không commit private key, file Vault password hay artifact chứa secret.

## 10. Bước 7 — Tạo `ansible.cfg`

Nội dung file `ansible.cfg`:

~~~ini
[defaults]
inventory = inventory/hosts.yml
host_key_checking = True
forks = 5
timeout = 15
retry_files_enabled = False

[ssh_connection]
pipelining = True
~~~

Giải thích:

- `inventory`: đường dẫn file inventory mặc định cho lệnh chạy từ project.
- `host_key_checking = True`: không tự bỏ xác thực SSH host key.
- `forks = 5`: số worker tối đa Ansible có thể dùng đồng thời; với chỉ ba hosts không cần cao.
- `timeout = 15`: timeout kết nối mặc định, không phải bảo đảm mọi module kết thúc trong 15 giây.
- `pipelining = True`: giảm một số round trip SSH; trên hệ thống sudo có chính sách `requiretty` hoặc plugin đặc thù có thể cần điều chỉnh. Ubuntu Server lab thông thường không gặp yêu cầu đó.

Ansible có **quy tắc tìm file cấu hình và precedence**: biến môi trường `ANSIBLE_CONFIG` hoặc file `ansible.cfg` ở vị trí khác có thể làm thay đổi kết quả. Khi nghi ngờ, dùng:

~~~bash
ansible --version
ansible-config dump --only-changed
~~~

Kiểm tra dòng `config file` trong `ansible --version` để chắc rằng lệnh đang đọc đúng `~/ansible-lab/ansible.cfg`. Ansible có cơ chế tránh tự tải `ansible.cfg` trong thư mục làm việc **world-writable** vì rủi ro bảo mật; giữ project với quyền thư mục hợp lý.

## 11. Bước 8 — Tạo inventory YAML nhiều nhóm

Nội dung `inventory/hosts.yml`:

~~~yaml
---
all:
  children:
    lab_linux:
      children:
        web:
          hosts:
            web01:
              ansible_host: 192.168.56.21
            web02:
              ansible_host: 192.168.56.22
        db:
          hosts:
            db01:
              ansible_host: 192.168.56.23

  vars:
    ansible_user: ops
    ansible_ssh_private_key_file: /home/student/.ssh/id_ed25519_ansible_lab
    ansible_python_interpreter: /usr/bin/python3
~~~

**Chỉnh lại đường dẫn private key** nếu user control node không phải `student`. Đường dẫn ở đây thuộc **control node**. Không được copy private key sang managed nodes.

Phân loại host:

- `all`: nhóm gốc.
- `lab_linux`: nhóm cha chứa toàn bộ ba managed nodes.
- `web`: hai máy cần triển khai web server.
- `db`: một máy mô phỏng vai trò database, hiện tại chỉ được cấu hình baseline.
- `ansible_host`: địa chỉ Ansible sẽ kết nối.
- `ansible_user`: account SSH trên máy đích.
- `ansible_ssh_private_key_file`: key để xác thực SSH.
- `ansible_python_interpreter`: interpreter Python trên managed node dùng cho Ansible modules.

### Tại sao không đặt `ansible_password` vào inventory?

Mật khẩu plaintext trong `inventory/hosts.yml` dễ bị commit, log và copy sang máy khác. Key lab có passphrase + agent là phương án tốt hơn cho bài này. Khi có môi trường bắt buộc mật khẩu hoặc machine credentials, sử dụng **Ansible Vault** hoặc secret manager/Controller Credentials, không đặt plaintext trong file.

### Tạo biến dùng chung và biến theo nhóm

`inventory/group_vars/all.yml`:

~~~yaml
---
lab_marker_name: "ansible-lab"
lab_baseline_packages:
  - ca-certificates
  - curl
~~~

`inventory/group_vars/web.yml`:

~~~yaml
---
lab_http_port: 80
lab_page_title: "Ansible Lab"
~~~

`inventory/host_vars/web01.yml`:

~~~yaml
---
lab_node_color: "blue"
~~~

`inventory/host_vars/web02.yml`:

~~~yaml
---
lab_node_color: "green"
~~~

Như vậy, cả ba host có `lab_baseline_packages`; riêng `web01` và `web02` có `lab_http_port`, `lab_page_title`, đồng thời mỗi web node có nhãn riêng. Trong playbook, Jinja2 sẽ dùng `{{ inventory_hostname }}` và `{{ lab_node_color }}` để render trang khác nhau từ **cùng một template**.

Không khai báo `lab_node_color` cho `db01` vì playbook web không chạy trên nhóm đó. Đây là một cách tổ chức biến dựa trên nhiệm vụ, không nhân bản cấu hình riêng cho từng server.

## 12. Bước 9 — Kiểm tra inventory trước khi kết nối

Từ `~/ansible-lab` trên control node:

~~~bash
ansible-inventory --graph
ansible lab_linux --list-hosts
ansible web --list-hosts
ansible db --list-hosts
~~~

Kỳ vọng:

~~~text
lab_linux: 3 hosts
web:       2 hosts (web01, web02)
db:        1 host  (db01)
~~~

Con số này là **kỳ vọng theo inventory bài học**, không phải output nguyên văn của Ansible. `ansible-inventory --graph` hiển thị cây nhóm, không nhất thiết xuất ba dòng như bảng trên.

Để kiểm tra biến đã được kết hợp trên một host:

~~~bash
ansible-inventory --host web01
ansible-inventory --host web02
~~~

Dữ liệu inventory có thể chứa secret ở dự án thật, nên **không in `--list` hoặc `--host` lên log CI công khai** khi có Vault đã giải mã, token hoặc thông tin mạng nhạy cảm.

### Vì sao phải xác minh nhóm trước khi chạy playbook?

Một sai sót ở `hosts: all` thay vì `hosts: web` có thể cài Nginx lên cả máy `db01`. Trong production, tác động này có thể lớn hơn rất nhiều. Trước khi apply, chạy `--list-hosts` và dùng `--limit` để bảo đảm host đích đúng như đã phê duyệt.

## 13. Bước 10 — Kiểm tra SSH và Python qua Ansible

`ansible.builtin.ping` không phải ICMP ping. Module này kiểm tra Ansible có thể **kết nối, chuyển và thực thi Python module** trên target hay không.

~~~bash
# Không cần sudo; chỉ dùng SSH key và Python đã chuẩn bị
ansible lab_linux -m ansible.builtin.ping
~~~

Kết quả thành công điển hình:

~~~text
web01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
web02 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
db01 | SUCCESS => {
    "changed": false,
    "ping": "pong"
}
~~~

Định dạng callback có thể khác theo phiên bản Ansible, nhưng **`SUCCESS` và `pong`** là dấu hiệu quan trọng. Nếu `ping` module lỗi, đừng sửa playbook package/template ngay; hãy giải quyết SSH, key, interpreter hoặc quyền truy cập trước.

### Một số ad-hoc commands chỉ đọc

~~~bash
ansible lab_linux -m ansible.builtin.command -a "hostname"
ansible lab_linux -m ansible.builtin.command -a "id -un"
ansible lab_linux -m ansible.builtin.command -a "uname -s"
~~~

`ansible.builtin.command` không qua shell POSIX mặc định; nếu cần lệnh phức tạp, ưu tiên `argv` để tách tham số thay vì nối dữ liệu chưa tin cậy thành một chuỗi shell.

Kiểm tra quyền sudo trong lần chạy Ansible bằng **mật khẩu sudo được hỏi trực tiếp**:

~~~bash
ansible lab_linux \
  -m ansible.builtin.command \
  -a "id -un" \
  --become \
  --ask-become-pass
~~~

Kỳ vọng trả `root` trên các VM. **Lưu ý:** với `--ask-become-pass`, một lần gọi thông thường nhận **một giá trị sudo password** để dùng cho các hosts. Bài lab nên dùng một mật khẩu sudo tạm thời nhất quán cho account `ops` trên ba VM **chỉ trong lab**, hoặc xử lý credential riêng từng host bằng Vault/secret manager. Không dùng lại mật khẩu này cho dịch vụ thật.

Nếu muốn giữ mật khẩu sudo khác nhau, hãy chạy từng host qua `--limit` và prompt tương ứng, hoặc khai báo `ansible_become_password` theo host **trong Vault mã hóa**. Đừng đặt các mật khẩu vào inventory plaintext hoặc đối số `-e ansible_become_password=...`.

## 14. Bước 11 — Viết playbook baseline cho cả ba máy

Nội dung `playbooks/baseline.yml`:

~~~yaml
---
- name: Thiết lập cấu hình nền cho các Linux lab nodes
  hosts: lab_linux
  gather_facts: true
  become: true
  serial: 1

  pre_tasks:
    - name: Chỉ cho phép Ubuntu lab có phiên bản phù hợp
      ansible.builtin.assert:
        that:
          - ansible_facts['distribution'] == 'Ubuntu'
          - (ansible_facts['distribution_major_version'] | int) >= 22
          - inventory_hostname in groups['lab_linux']
        fail_msg: "Playbook này chỉ dành cho các Ubuntu VM lab đã khai báo."
        quiet: true

  tasks:
    - name: Cài các gói nền
      ansible.builtin.apt:
        name: "{{ lab_baseline_packages }}"
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Tạo thư mục cấu hình do Ansible quản lý
      ansible.builtin.file:
        path: /etc/ansible-lab
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Ghi dấu nhận diện host
      ansible.builtin.copy:
        dest: /etc/ansible-lab/node.conf
        owner: root
        group: root
        mode: "0644"
        content: |
          managed_by={{ lab_marker_name }}
          inventory_name={{ inventory_hostname }}
          distribution={{ ansible_facts['distribution'] }}

    - name: Đọc lại file thực tế sau khi thay đổi
      ansible.builtin.stat:
        path: /etc/ansible-lab/node.conf
        follow: false
      register: marker_file
      when: not ansible_check_mode

    - name: Kiểm tra file tồn tại với quyền được mong đợi
      ansible.builtin.assert:
        that:
          - marker_file.stat.isreg | default(false)
          - (marker_file.stat.mode | default('')) == '0644'
          - (marker_file.stat.pw_name | default('')) == 'root'
        fail_msg: "node.conf thiếu hoặc sai loại/owner/mode."
      when: not ansible_check_mode
~~~

### Vì sao chọn các module này?

| Task | Module | Ý nghĩa |
|---|---|---|
| Chặn sai mục tiêu | `ansible.builtin.assert` | Fail sớm nếu không đúng OS/phạm vi |
| Cài package | `ansible.builtin.apt` | Khai báo trạng thái `present`, không tự dùng shell |
| Tạo thư mục | `ansible.builtin.file` | Đảm bảo owner/group/mode |
| Ghi cấu hình | `ansible.builtin.copy` | Chỉ thay đổi nếu nội dung hoặc metadata khác |
| Đọc kết quả | `ansible.builtin.stat` | Quan sát trạng thái file thật |
| Hậu kiểm | `ansible.builtin.assert` | Không dựa duy nhất vào cờ `changed` |

`serial: 1` giúp thay đổi từng host trong bài lab; nó không tự rollback nếu một host thất bại. `become: true` dùng sudo chỉ vì các task phải ghi `/etc` và cài package. Không đặt credential trong playbook; khi chạy dùng `-K`.

### Chạy kiểm tra trước

~~~bash
# Kiểm tra cú pháp và các thành phần có thể tải
ansible-playbook playbooks/baseline.yml --syntax-check

# Xem những host nào sẽ chịu tác động
ansible-playbook playbooks/baseline.yml --list-hosts

# Chỉ mô phỏng trên một canary
ansible-playbook playbooks/baseline.yml \
  --limit web01 --check --diff --ask-become-pass
~~~

**Giới hạn của check mode trên máy mới:** `apt`, `file`, `copy` có khả năng mô phỏng nhưng một task có thể phụ thuộc thư mục hoặc package mà task trước **mới dự báo tạo, chưa thực sự tạo**. Vì thế `--check --diff` trên máy sạch có thể báo thay đổi dự kiến hoặc thất bại ở bước phụ thuộc; không phải lúc nào cũng mô phỏng được cả chuỗi. Các task hậu kiểm file được skip có chủ đích vì file sau khi apply chưa tồn tại thật.

### Áp dụng một host trước, rồi mở rộng

~~~bash
# Canary: web01
ansible-playbook playbooks/baseline.yml \
  --limit web01 --ask-become-pass

# Khi web01 đã đạt hậu kiểm, chạy lần lượt trên cả nhóm
ansible-playbook playbooks/baseline.yml \
  --ask-become-pass
~~~

Trong lần chạy nhóm, `web01` đã đạt trạng thái từ trước, nên các task quản lý file/package trên `web01` thường báo `ok`; `web02` và `db01` có thể báo `changed` khi tạo trạng thái lần đầu.

### Xác minh trực tiếp

~~~bash
ansible lab_linux \
  -m ansible.builtin.command \
  -a "cat /etc/ansible-lab/node.conf"
~~~

Output dự kiến có ba hostname khác nhau, nhưng cùng `managed_by=ansible-lab`. Không dùng `cat` với file cấu hình có secret trong production; trong bài này file chỉ chứa thông tin lab không nhạy cảm.

## 15. Bước 12 — Dùng biến theo nhóm để triển khai Nginx lên hai web nodes

Chúng ta muốn **cùng một playbook** tạo trang web khác nhau trên `web01` và `web02` mà không sao chép file HTML theo từng host.

### 15.1. Tạo template HTML

Tệp `playbooks/templates/index.html.j2`:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>{{ lab_page_title | e }}</title>
</head>
<body>
  <h1>Managed by Ansible lab</h1>
  <p>Node: {{ inventory_hostname | e }}</p>
  <p>Label: {{ lab_node_color | e }}</p>
  <p>Port: {{ lab_http_port }}</p>
</body>
</html>
~~~

Các biến được nạp theo nhóm/host:

- `lab_page_title` và `lab_http_port` lấy từ `inventory/group_vars/web.yml`.
- `lab_node_color` trên `web01` là `blue`, trên `web02` là `green`.
- `inventory_hostname` là tên host trong inventory chứ không phải luôn trùng `hostname` trên OS.
- Filter `| e` của Jinja2 escape chuỗi khi đưa vào HTML. Trong lab các giá trị đã được quy định, nhưng đây vẫn là thói quen tốt khi render dữ liệu thành HTML.

### 15.2. Tạo playbook web

Tệp `playbooks/web.yml`:

~~~yaml
---
- name: Cài Nginx và trang nhận diện trên web nodes
  hosts: web
  gather_facts: true
  become: true
  serial: 1

  pre_tasks:
    - name: Kiểm tra cấu hình web chỉ dùng cho Ubuntu lab
      ansible.builtin.assert:
        that:
          - ansible_facts['distribution'] == 'Ubuntu'
          - lab_http_port is integer
          - lab_http_port == 80
          - lab_node_color in ['blue', 'green']
          - inventory_hostname in groups['web']
        fail_msg: "Host hoặc biến web nằm ngoài phạm vi lab."
        quiet: true

  tasks:
    - name: Cài Nginx trên hai host web
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Đảm bảo thư mục web root tồn tại
      ansible.builtin.file:
        path: /var/www/html
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Render trang web từ template dùng chung
      ansible.builtin.template:
        src: templates/index.html.j2
        dest: /var/www/html/index.html
        owner: root
        group: root
        mode: "0644"

    - name: Đảm bảo Nginx đã bật và chạy
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    - name: Chờ HTTP phục vụ trang mới
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ lab_http_port }}/"
        method: GET
        status_code: 200
        return_content: true
      register: web_health
      retries: 5
      delay: 2
      until: (web_health.status | default(0)) == 200
      changed_when: false
      when: not ansible_check_mode

    - name: Xác nhận trang web mang dấu lab và đúng host
      ansible.builtin.assert:
        that:
          - "'Managed by Ansible lab' in web_health.content"
          - "inventory_hostname in web_health.content"
        fail_msg: "Nginx trả HTTP nhưng nội dung chưa đúng."
      when: not ansible_check_mode
~~~

**Các giả định quan trọng:**

- Ubuntu package `nginx` ở lab sử dụng cấu hình default site phục vụ file `/var/www/html/index.html` qua cổng 80. Nếu bạn đã thay Nginx site config hoặc có dịch vụ khác chiếm port 80, cần kiểm tra và sửa trên **lab** trước.
- Không có custom Nginx config ở bài này, nên **không cần reload Nginx** khi thay nội dung static HTML.
- `uri` chạy **trên managed node** do không có `delegate_to`; `127.0.0.1` là loopback của `web01`/`web02`. Kiểm tra này chưa chứng minh control node có thể truy cập qua host-only network, nên phải có phép thử bên ngoài sau đó.
- `uri` được skip trong check mode vì package và service có thể chưa tồn tại, và một dự báo thay đổi không tạo endpoint thật.
- Các task viết file luôn dùng mode được quote; trong production, HTML có thể chứa dữ liệu nhạy cảm khác và cần policy khác.

### 15.3. Chạy canary rồi chạy toàn nhóm

~~~bash
ansible-playbook playbooks/web.yml --syntax-check
ansible-playbook playbooks/web.yml --list-hosts

# Xem trước riêng web01
ansible-playbook playbooks/web.yml \
  --limit web01 --check --diff --ask-become-pass

# Áp dụng canary thật trên web01
ansible-playbook playbooks/web.yml \
  --limit web01 --ask-become-pass
~~~

Kiểm tra từ **`ansctl`**, không phải từ managed node:

~~~bash
curl --fail --silent --show-error http://192.168.56.21/
~~~

Kết quả mong đợi có:

~~~html
<h1>Managed by Ansible lab</h1>
<p>Node: web01</p>
<p>Label: blue</p>
~~~

Khi canary đạt:

~~~bash
# Chạy trên nhóm web; web01 sẽ được kiểm tra lại, web02 được cài mới
ansible-playbook playbooks/web.yml --ask-become-pass

# Kiểm tra cả hai từ control node
curl --fail --silent --show-error http://192.168.56.21/
curl --fail --silent --show-error http://192.168.56.22/
~~~

Nếu `curl` từ `ansctl` không vào được nhưng task `uri` trên web node thành công, vấn đề thường thuộc **firewall/host-only network**, không phải template HTML. Xem phần chẩn đoán trước khi sửa playbook.

### 15.4. Xác minh `db01` không bị cài web server

~~~bash
ansible db -m ansible.builtin.command -a "hostname"
ansible db -m ansible.builtin.ping
~~~

Không chạy `web.yml` trên nhóm `db`. Trong bài lab được tạo mới và chưa cài ứng dụng khác, `db01` **không được playbook web cài Nginx**. Nếu Nginx đã có từ trước vì một lý do khác, bài không thể khẳng định package tuyệt đối vắng mặt; tiêu chí cần đánh giá là **phạm vi playbook đúng nhóm**, không tự xóa Nginx có sẵn ở máy khác.

## 16. Bước 13 — Kiểm tra idempotence

Một đặc điểm quan trọng của Ansible là **khai báo trạng thái mong muốn**. Nếu hệ thống đã đúng, chạy lại nên hạn chế tối đa thay đổi không cần thiết.

### Lần đầu

Khi chưa cài Nginx, task `apt` và `template` thường báo `changed`. `service state: started` có thể thay đổi nếu dịch vụ chưa chạy.

### Lần thứ hai

~~~bash
ansible-playbook playbooks/baseline.yml --ask-become-pass
ansible-playbook playbooks/web.yml --ask-become-pass
~~~

Kỳ vọng trong `PLAY RECAP`: các task quản lý package/file/service đã đạt trạng thái sẽ báo `ok` và **không tiếp tục tạo thay đổi vô nghĩa**. Tuy vậy, `apt update_cache` có thể báo thay đổi khi làm mới cache theo thời gian; `cache_valid_time: 3600` giúp tránh cập nhật cache liên tục trong cùng giờ lab. Vì vậy, khi đánh giá idempotence, phân biệt task **làm mới metadata** với task sửa resource thực tế.

| Task | Lần đầu trên host sạch | Lần hai cùng input |
|---|---|---|
| `apt state: present` | Có thể `changed` | Thường `ok` nếu gói đã có |
| `file state: directory` | `changed` khi tạo | `ok` khi đúng |
| `copy/template` | `changed` khi khác nội dung | `ok` khi giống |
| `service state: started` | Có thể `changed` | `ok` khi đã chạy |
| `uri`, `assert` | Không thay đổi | Không thay đổi |

**Không đánh giá idempotence bằng mỗi con số `changed=0` nếu có task mang bản chất thay đổi theo thời gian** (cache update, timestamp, rolling deployment) hoặc nếu module không hỗ trợ check mode đúng cách. Hãy xem thay đổi có thật sự cần thiết theo trạng thái mong muốn hay không.

### Tạo drift có chủ đích trên lab

Trên `web01`, từ console và trong phạm vi VM lab, thay nội dung HTML thủ công rồi chạy lại `web.yml`. Bạn sẽ thấy `template` phát hiện sai khác và trả trang về nội dung mong muốn. Đây là **configuration drift**. Sau đó chạy thêm một lần để thấy `ok`.

Đừng áp dụng thí nghiệm tương tự với file production hoặc file chứa secret mà không có backup và quy trình thay đổi.

## 17. Bước 14 — Tập sử dụng `--limit` và `serial`

Ba lệnh rất dễ nhầm:

~~~bash
# Chỉ xem host target, không thay đổi gì
ansible-playbook playbooks/baseline.yml --list-hosts

# Chỉ chạy trên host web02
ansible-playbook playbooks/baseline.yml \
  --limit web02 --ask-become-pass

# Chạy trên mọi host trong playbook (lab_linux), serial=1 theo play
ansible-playbook playbooks/baseline.yml --ask-become-pass
~~~

| Cơ chế | Tác dụng | Giới hạn |
|---|---|---|
| `hosts: lab_linux` | Nhóm target do play định nghĩa | Nếu inventory sai, phạm vi có thể rộng hơn dự kiến |
| `hosts: web` | Chỉ web hosts | Không ảnh hưởng `db` nếu group phân loại đúng |
| `--limit web01` | Giao của pattern `hosts` với giới hạn command line | Không thay thế review nội dung task |
| `serial: 1` | Xử lý một host trong mỗi batch | Không tự đảm bảo trạng thái dịch vụ hoặc rollback |
| `--check` | Dự báo thay đổi nơi module hỗ trợ | Không chứng minh trạng thái sau khi apply |
| `--diff` | Hiển thị trước/sau ở module hỗ trợ | Có thể làm lộ secret khi dùng production |
| `--ask-become-pass` / `-K` | Hỏi sudo password tại runtime | Một prompt chung có thể không hợp với mật khẩu khác nhau theo host |

Để dừng rollout nếu một host thật sự fail, có thể thêm `any_errors_fatal: true` ở play có `serial`, hoặc tổ chức pipeline gate từng nhóm. Nhưng **mất SSH hoặc mất kết nối quản trị không tự rollback** qua cơ chế này. Trong lab chúng ta có console và snapshot làm đường phục hồi.

## 18. Kết quả cuối cùng nên thu thập

Có thể dùng một bảng tự đánh giá sau khi chạy:

| Host | SSH/pong | Baseline file | Nginx | HTTP từ control node |
|---|---|---|---|---|
| `web01` | PASS | PASS | PASS | PASS |
| `web02` | PASS | PASS | PASS | PASS |
| `db01` | PASS | PASS | Không thuộc scope web | Không yêu cầu |

Đây là **bảng mục tiêu**, chưa phải kết quả thực tế trên máy của bạn. Chỉ đánh dấu PASS sau khi đã xem output thật.

### Lấy facts và thông tin runtime

~~~bash
ansible lab_linux \
  -m ansible.builtin.setup \
  -a 'filter=ansible_distribution*'

ansible web \
  -m ansible.builtin.command \
  -a "hostname"
~~~

`setup` cung cấp facts và có thể trả nhiều dữ liệu; filter giúp giảm khối lượng output. Khi lưu artifacts từ CI, chỉ giữ các trường cần cho mục tiêu kiểm tra, không vô tình xuất IP/username/secret ra log công khai.

### Phân biệt ba phép kiểm tra

1. **SSH trực tiếp:** khẳng định SSH, host key và tài khoản hoạt động.
2. **Ansible ping:** khẳng định Ansible có thể sử dụng kết nối và Python để chạy module.
3. **HTTP health từ control node:** khẳng định ứng dụng web nghe trên địa chỉ mạng mà control node truy cập được.

Mỗi phép kiểm tra một lớp; không dùng một kết quả `pong` để kết luận Nginx đã hoạt động tốt.

## 19. Xử lý sự cố theo lớp

### Cây chẩn đoán

~~~mermaid
flowchart TD
    A["ansible lab_linux -m ping thất bại"] --> B{"Ping IP trên host-only được?"}
    B -- Không --> C["Kiểm tra adapter / IP / Netplan / firewall"]
    B -- Có --> D{"SSH trực tiếp thành công?"}
    D -- Không --> E["sshd / user / key / host key / port 22"]
    D -- Có --> F{"Python trên managed node có?"}
    F -- Không --> G["Cài Python phù hợp qua console/authorized bootstrap"]
    F -- Có --> H["Kiểm tra inventory, ansible.cfg, interpreter, -vvv"]
    H --> I{"become chỉ thất bại ở playbook ghi /etc?"}
    I -- Có --> J["sudo quyền và -K / Vault password"]
    I -- Không --> K["Xem lỗi module thực tế, collections và target state"]
~~~

### Bảng triệu chứng và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra đầu tiên |
|---|---|---|
| `Network is unreachable` | Host-only adapter không cùng network / sai IP | `ip -br address`, `ip route` trên từng VM |
| `Connection timed out` | Firewall, sshd chưa chạy, card mạng disconnected | `ping`, `sudo systemctl status ssh` qua console |
| `Connection refused` | SSH server chưa lắng nghe cổng 22 | `sudo ss -lntp`, `systemctl status ssh` |
| `Permission denied (publickey)` | Sai user/key, public key chưa vào authorized_keys | SSH trực tiếp với `-i`, quyền `~/.ssh` |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | VM được tạo lại hoặc host key khác | Xác minh fingerprint qua console trước khi cập nhật known_hosts |
| `/usr/bin/python3 not found` | Python chưa cài hoặc interpreter path sai | `ssh ops@IP 'command -v python3'` |
| `No module named apt` | Thiếu `python3-apt` hoặc interpreter khác | Cài package đúng trên VM, xem Python interpreter |
| `Missing sudo password` | Playbook có `become: true` nhưng chưa cấp mật khẩu | Dùng `--ask-become-pass` hoặc credential Vault |
| `ops is not in the sudoers file` | User chưa được cấp quyền theo policy | Sửa qua console/admin lab; không tắt security |
| `Could not match supplied host pattern` | Inventory group sai tên hoặc cấu hình chưa được đọc | `ansible-inventory --graph`, `ansible --version` |
| `Undefined variable: lab_node_color` | `host_vars` sai vị trí hoặc play nhắm nhầm nhóm | Kiểm tra `inventory/host_vars/web01.yml` và `hosts: web` |
| `Template not found` | Template sai đường dẫn | `playbooks/templates/index.html.j2` và `src` |
| `apt update failed` | NAT/DNS/mirror không hoạt động | `getent hosts archive.ubuntu.com`, `ip route` |
| `Nginx failed to start` | Port 80 bị chiếm, config lỗi, package không hoàn chỉnh | `ss -lntp`, `systemctl status nginx`, `journalctl` |
| `uri 200` nhưng `curl` từ ansctl thất bại | Loopback OK nhưng firewall/host-only chặn | Port 80 trên web VM, `ufw status`, route |
| Check mode fail trên host mới | Task sau phụ thuộc state chưa thực sự tạo | Đọc đúng task bị lỗi; test apply lab với snapshot |
| `WARNING inventory config` | File YAML indent sai hoặc `ansible.cfg` khác | `ansible-inventory --graph` và `ansible --version` |

**Không bật `host_key_checking=False`, tắt firewall toàn máy hoặc đổi sudo thành `NOPASSWD: ALL` chỉ để che lỗi.** Trong lab có console để kiểm tra chính xác nguyên nhân; việc bỏ security controls làm kết quả thực hành dễ chạy hơn nhưng tạo thói quen vận hành sai.

### Verbosity khi chẩn đoán

~~~bash
ansible web01 -m ansible.builtin.ping -vvv
~~~

`-vvv` có thể giúp xem SSH plugin, đường dẫn module và interpreter. Không xuất log verbosity cao lên ticket/CI công khai nếu project có credential, token hoặc inventory nhạy cảm. Với secret, dùng `no_log: true` và vault/secret manager đúng chỗ.

## 20. Cấp độ nâng cao: thêm host, biến và roles

Khi phần cơ bản đã ổn định, hãy thử các bài nhỏ không cần xây lại toàn bộ môi trường.

### Bài mở rộng A — Thêm `web03`

- Tạo thêm một Ubuntu managed VM host-only `192.168.56.24`.
- Cài SSH/Python, thêm public key, xác nhận SSH.
- Thêm `web03` vào nhóm `web`, tạo `inventory/host_vars/web03.yml` với `lab_node_color` thuộc tập được chấp nhận hoặc điều chỉnh allowlist.
- Chạy `--list-hosts` rồi `--limit web03`, không thay các host còn lại.
- Xác minh trang trên `http://192.168.56.24/`.

Đây là điểm bạn thấy lợi ích của Ansible: **không cần copy-playbook** để thêm một host cùng role.

### Bài mở rộng B — Tách tasks thành role

Có thể chuyển task baseline vào `roles/lab_baseline/tasks/main.yml` và gọi role từ playbook. Chỉ làm sau khi bạn hiểu rõ vì sao root của `roles/.../tasks/main.yml` là **danh sách tasks**, không phải một play có `hosts`. Giữ biến trong defaults/vars theo policy và xem xét idempotence.

### Bài mở rộng C — Dùng Vault cho một secret giả

Tạo một file Vault chứa **secret giả** để luyện workflow, ví dụ `lab_demo_token`. Sau đó viết playbook chỉ dùng nó trong một task `no_log: true` trên lab, không in plaintext và không commit Vault password. Thực hành `ansible-vault create`, `view`, `edit` với `--vault-id lab@prompt`.

Không dùng secret thật, password production hoặc private key công ty cho bài luyện tập.

### Bài mở rộng D — Dùng Execution Environment

Sau khi đã chạy qua venv, thử đóng gói Ansible + collections vào EE có image digest được ghi nhận. Dùng cùng digest ở laptop/CI/Controller để giảm khác biệt runtime. **EE là runtime của Ansible**, không thay thế các managed VMs hay giải quyết mọi khác biệt inventory/credential/network.

## 21. Bảo vệ phòng lab và tránh các thói quen nguy hiểm

| Biện pháp | Lý do |
|---|---|
| Dùng mạng host-only + NAT thay vì bridged | Hạn chế tiếp xúc LAN thật |
| Tạo SSH key riêng cho lab | Không đưa credential production vào VM |
| Đặt passphrase và dùng ssh-agent | Giảm rủi ro nếu private key bị sao chép |
| Giữ host key checking bật | Tránh kết nối nhầm máy hoặc giả mạo |
| Chỉ cấp `become` khi task cần | Hạn chế tác động của lỗi biến/task |
| Không dùng `NOPASSWD: ALL` vô điều kiện | Tránh tạo đường sudo đặc quyền kéo dài |
| Không commit `.venv`, private key, Vault password | Giảm rò rỉ trong Git |
| Dùng `--limit` và `serial` | Kiểm soát số host thay đổi mỗi đợt |
| Kiểm tra `--list-hosts` trước apply | Ngăn chọn sai nhóm |
| Dùng `--check --diff` đúng phạm vi | Review thay đổi trước nhưng hiểu giới hạn |
| Snapshot VM trước bài thực hành | Có cách reset lab không phụ thuộc SSH |
| Chạy `assert` và HTTP healthchecks | Kiểm chứng trạng thái thật |

**Không dùng một SSH key lab trên production**. Nếu key lab bị lộ, thu hồi public key tương ứng ở các VM và tạo key mới. Nếu lưu project trong Git, giữ ignore rules đủ chặt và xem kỹ `git status` trước commit.

### Gợi ý `.gitignore`

~~~gitignore
.venv/
*.retry
*.log
*.pem
id_ed25519*
vault-password*
__pycache__/
.pytest_cache/
~~~

Đây là gợi ý cho **dự án thực hành**. Ignore rules không thay thế việc kiểm tra secret đã từng bị commit hay chưa; nếu secret từng vào Git, phải thu hồi/rotate, không chỉ thêm `.gitignore`.

## 22. Reset hoặc thu dọn phòng lab

Cách an toàn và nhất quán nhất là **quay lại snapshot trước Ansible** hoặc xóa **chính các VM lab đã tạo**, sau khi xác nhận không có dữ liệu cần giữ.

1. Lưu các file playbook/inventory đã viết nếu muốn tiếp tục học.
2. Ghi nhận kết quả test, phiên bản Ansible và những lỗi đã xử lý.
3. Tắt bốn VM từ hypervisor.
4. Restore snapshot `fresh-ubuntu-before-ansible` để luyện lại từ đầu, hoặc xóa VM đúng tên trong hypervisor.
5. Khi clone/recreate VM, kiểm tra hostname, IP không trùng và **SSH host keys đã đổi**.
6. Chỉ cập nhật `known_hosts` sau khi đã xác minh fingerprint mới; không tắt host key checking.
7. Nếu đã dùng registry lab/secret giả, dọn đúng tài nguyên trong phạm vi lab đã được phê duyệt.

**Không đưa lệnh xóa đệ quy `/etc`, `/var/www` hoặc các VM theo wildcard vào một playbook cleanup chung.** Snapshot/VM deletion có phạm vi được xác định rõ thường ít rủi ro hơn khi bạn còn đang học.

## 23. Bài tập thực hành tự đánh giá

### Bài 1 — Kết nối hai lớp

Giải thích vì sao `ping -c 3 192.168.56.21` thành công nhưng `ansible web01 -m ansible.builtin.ping` thất bại. Hãy liệt kê các khả năng SSH user, public key, host key, sshd và Python trên managed node.

### Bài 2 — Thêm và loại host khỏi nhóm

Thêm `web03` vào inventory, chạy `ansible-inventory --graph`, rồi chạy `ansible web --list-hosts`. Xác minh số host thay đổi đúng. Sau đó loại host khỏi nhóm `web` và giải thích vì sao `playbooks/web.yml` không nên tác động tới node đó nữa.

### Bài 3 — Biến theo nhóm và host

Đổi `lab_node_color` của `web02` từ `green` thành `blue`, chạy `--check --diff` và sau đó apply trên `web02`. Vì sao cùng template vẫn có thể tạo HTML khác nhau ở các host?

### Bài 4 — Chặn sai OS

Trong một VM lab khác không phải Ubuntu, hãy thiết kế preflight `assert` từ `ansible_facts` để dừng trước khi chạy `apt`. Giải thích vì sao chỉ cần YAML parse thành công là chưa đủ đảm bảo package manager đúng.

### Bài 5 — Idempotence

Ghi lại `PLAY RECAP` của lần đầu và lần hai đối với `baseline.yml`, `web.yml`. Chỉ ra task nào không cần thay đổi nữa, task nào có thể đổi do update cache hoặc sự kiện ngoài playbook.

### Bài 6 — Kiểm tra đường quản trị

Giả sử bạn đổi firewall rule trên `web01` khiến control node không kết nối SSH được. Vì sao `block/rescue` trong cùng playbook chưa chắc cứu được VM? Làm thế nào dùng console/snapshot của hypervisor để khôi phục, và vì sao phải có đường phục hồi trước khi sửa mạng?

### Bài 7 — Secret và quyền

Nếu một bạn trong team đề xuất đặt `ansible_become_password: password123` trong `inventory/group_vars/all.yml`, hãy mô tả rủi ro và thiết kế thay thế bằng `-K`, Vault hoặc Controller Credentials. Secret nào không nên lưu vào image/VM lab?

### Bài 8 — Thiết kế canary

Đội có 20 host nhưng muốn thay cấu hình từng máy. Hãy đề xuất phối hợp `--limit`, `serial`, preflight/postcondition và kiểm tra từ một vantage point khác. Điều kiện nào phải đạt trước khi mở rộng triển khai?

### Câu hỏi ôn tập

1. Vì sao Ansible cần cài ở `ansctl` nhưng không nhất thiết cài ở các Linux managed nodes?
2. Hai network adapters NAT và host-only giải quyết hai nhu cầu nào?
3. `ansible.builtin.ping` khác ICMP `ping` ra sao?
4. `ansible_user` và `ansible_host` là gì?
5. Vì sao phải dùng SSH host key checking khi copy public key lần đầu?
6. `--ask-become-pass` dùng cho vấn đề nào?
7. `inventory/group_vars/web.yml` được áp dụng cho những host nào?
8. Vì sao `web.yml` với `hosts: web` không nên cài Nginx cho `db01`?
9. `--syntax-check` có xác minh Nginx thật sự chạy không?
10. `--check --diff` có thay thế apply staging và postcondition không?
11. Vì sao cần chạy lại playbook để thử idempotence?
12. Tại sao `curl` từ control node là phép thử bổ sung cho `uri` ở localhost của managed node?
13. Trong playbook, `become: true` có làm tăng tác động khi đầu vào sai không?
14. Nếu một VM thay IP, bạn cần cập nhật ở đâu và kiểm tra lớp nào đầu tiên?
15. Vì sao snapshot cần được tạo trước khi thực hành firewall/route?

**Gợi ý đáp án:** (1) control node điều phối, managed node chạy modules qua SSH/Python; (2) tải gói Internet và kết nối nội bộ; (3) Ansible ping kiểm tra module execution; (4) user đăng nhập và địa chỉ target; (5) xác nhận đúng host; (6) mật khẩu sudo; (7) `web01` và `web02`; (8) nhóm `db` không thuộc `web`; (9) không; (10) không; (11) phát hiện thay đổi vô nghĩa; (12) đo network path từ ansctl; (13) có; (14) inventory cùng kiểm tra IP/network; (15) có đường phục hồi ngoài SSH.

## 24. Tổng kết

Phòng lab với một control node và nhiều Linux managed nodes cho thấy những thành phần cốt lõi của Ansible hoạt động cùng nhau ra sao:

- **Control node:** nơi cài Ansible, giữ project, inventory và mở SSH.
- **Managed nodes:** các máy Linux có SSH server, Python và quyền phù hợp để nhận module.
- **Inventory:** mô tả nhóm `lab_linux`, `web`, `db`, địa chỉ và biến kết nối.
- **Playbook:** diễn đạt trạng thái mong muốn, dùng module idempotent thay vì script thủ công.
- **Jinja2/variables:** cùng một template nhưng render nội dung khác nhau theo host.
- **Kiểm tra an toàn:** xác minh SSH, chạy `--list-hosts`, `--syntax-check`, `--check --diff`, áp dụng canary và đọc trạng thái thật sau khi chạy.
- **Vận hành nhiều máy:** `--limit` và `serial` hạn chế phạm vi, còn snapshot/console cung cấp cách phục hồi khi mất kết nối.

Kết quả quan trọng nhất không phải “Nginx đã được cài lên hai VM”, mà là bạn đã xây được một **môi trường thực hành có thể kiểm chứng**, có thể chạy lại và mở rộng để học roles, collections, Ansible Vault, testing, execution environments và CI/CD mà không phụ thuộc vào hệ thống production.

## Tài liệu chính thức tham khảo

- [Ansible — Getting started](https://docs.ansible.com/projects/ansible/latest/getting_started/index.html): control node, inventory và managed nodes.
- [Ansible — Start automating](https://docs.ansible.com/projects/ansible/latest/getting_started/get_started_ansible.html): tạo project và cài Ansible.
- [Ansible — Building an inventory](https://docs.ansible.com/projects/ansible/latest/getting_started/get_started_inventory.html): nhóm host, connection variables và Ansible ping.
- [Ansible — Creating a playbook](https://docs.ansible.com/projects/ansible/latest/getting_started/get_started_playbook.html): cấu trúc play, task và module.
- [Ansible — Connecting to remote hosts](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): inventory YAML, host/group variables, connection data.
- [Ansible — SSH connection plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ssh_connection.html): SSH, key, timeout và host key checking.
- [Ansible — `ansible.builtin.ping`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html): kiểm tra Ansible module execution.
- [Ansible — `ansible.builtin.apt`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/apt_module.html): cài package, update cache và check mode.
- [Ansible — `ansible.builtin.template`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): Jinja2, kiểm soát nội dung và quyền file.
- [Ansible — `ansible.builtin.uri`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html): HTTP status và output để kiểm tra ứng dụng.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): phạm vi mô phỏng và giới hạn của dry-run.
- [Ansible — Privilege escalation](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html): `become`, sudo và các nguồn mật khẩu.
- [Ubuntu Server — Configuring networks](https://ubuntu.com/server/docs/configuring-networks/): Netplan, interface, IP tĩnh và áp dụng network config.
