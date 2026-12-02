# Tối ưu SSH multiplexing và đánh giá pipelining

## 1. Vì sao một playbook nhiều task có thể chạy chậm?

Ansible thường thực thi nhiều task trên nhiều máy qua kết nối SSH. Một task ngắn như kiểm tra một file có thể chỉ mất vài mili giây trên host, nhưng tổng thời gian playbook còn bao gồm xác thực SSH, thiết lập kênh truyền, gửi nội dung module, khởi động Python từ xa và chuyển kết quả về controller. Khi quản lý hàng chục hoặc hàng trăm host, chi phí lặp lại này có thể trở thành nút thắt cổ chai.

Hai cơ chế thường được nhắc tới khi tối ưu là **SSH multiplexing** và **Ansible pipelining**. Chúng giải quyết các loại overhead khác nhau:

- **SSH multiplexing:** dùng lại một kết nối SSH đã xác thực, tạo các phiên/kênh mới qua kết nối đó thay vì thực hiện lại toàn bộ quá trình bắt tay và xác thực cho mỗi lệnh.
- **Ansible pipelining:** giảm một số bước truyền file module và thiết lập kết nối phụ khi chạy module được hỗ trợ, bằng cách đưa nội dung module qua kênh thực thi thay vì trước tiên chép một file module lên remote host.

Điều quan trọng là **OpenSSH multiplexing đã được bật theo cấu hình mặc định của plugin `ansible.builtin.ssh`** trong các phiên bản `ansible-core` hiện hành: `ControlMaster=auto` và `ControlPersist=60s`. Pipelining thường **tắt mặc định** vì có thể xung đột với một số chính sách privilege escalation như `sudo requiretty`. Vì thế, thay vì nói 'bật multiplexing chắc chắn nhanh hơn', bài học sẽ kiểm tra cấu hình thực tế rồi **đo ba phương án một cách có kiểm soát**.

Kết thúc bài học, bạn sẽ có thể:

1. Giải thích sự khác nhau giữa SSH connection reuse và cách Ansible chuyển/khởi chạy module.
2. Kiểm tra `ssh_args`, `control_path_dir`, `pipelining`, `forks` và nguồn cấu hình hiệu lực.
3. Tạo inventory và playbook benchmark có thể chạy lặp lại trên **Linux lab được cấp phép**.
4. So sánh thời gian, đánh giá độ biến động và phân biệt kết quả **cold connection** với **warm connection**.
5. Bật pipelining theo nhóm host sau khi kiểm chứng `become`, quyền `sudo` và điều kiện bảo mật.
6. Nhận biết trường hợp tối ưu không có tác dụng hoặc thậm chí làm tăng lỗi khi chạy trên nhiều máy.

> **Phạm vi:** Ví dụ tập trung vào host Linux/Unix có Python, OpenSSH và connection plugin `ansible.builtin.ssh`. Không mặc định áp dụng giống hệt cho Windows WinRM/PSRP, các thiết bị mạng dùng `network_cli`/`httpapi`, hoặc các connection plugin khác. Những IP thuộc dải tài liệu chỉ là placeholder; không có host thật được cung cấp trong bài.

## 2. Mô hình chi phí của một task Ansible

Một tác vụ có thể gồm các bước sau:

```mermaid
flowchart TD
    A[Controller nhận play + inventory] --> B[Chuẩn bị SSH transport]
    B --> C{Đã có master SSH dùng lại?}
    C -->|Chưa| D[TCP / SSH handshake / xác thực]
    C -->|Có| E[Mở session qua master]
    D --> E
    E --> F{Pipelining được hỗ trợ và bật?}
    F -->|Không| G[Chuyển/stage module trên remote khi cần]
    F -->|Có| H[Gửi module qua kênh thực thi khi áp dụng được]
    G --> I[Chạy module trên host]
    H --> I
    I --> J[Đọc kết quả và chuyển sang task tiếp]
```

Đây là sơ đồ khái niệm: các action plugins, `raw`, `copy`, `template`, `fetch`, async và các connection plugins khác nhau có thể có đường thực thi khác; **không phải mọi task đều chép một file Python**.

Ta có thể hình dung:

```text
Tổng thời gian ≈ overhead controller + overhead SSH
               + overhead truyền/chạy module
               + thời gian xử lý thực tế trên host
               + thời gian chờ và scheduling giữa các host
```

Multiplexing chủ yếu giảm **overhead kết nối SSH lặp lại**; pipelining chủ yếu giảm **overhead tổ chức thực thi module**. Cả hai không làm một tác vụ cài package, restart database hoặc tải dữ liệu qua Internet chạy nhanh hơn về bản chất. Nếu 95% thời gian nằm ở các tác vụ dài, lợi ích tương đối có thể rất nhỏ.

## 3. SSH multiplexing: `ControlMaster`, `ControlPersist` và `ControlPath`

### 3.1. Cơ chế dùng lại kết nối

OpenSSH cho phép một SSH process tạo **master connection**, các SSH process sau dùng một **Unix-domain control socket** trên controller để mở session mới đi qua kết nối đã xác thực. Thông số chính:

| Tùy chọn SSH | Ý nghĩa | Tác động vận hành |
|---|---|---|
| `ControlMaster=auto` | Tự sử dụng master hiện có hoặc thiết lập master mới khi phù hợp | Giảm handshake cho các session nối tiếp đến cùng đích |
| `ControlPersist=60s` | Giữ master sau khi client session kết thúc trong thời gian cấu hình | Hữu ích khi các task tiếp tục kết nối sau một khoảng ngắn |
| `ControlPath` | Đường dẫn control socket local | Quyền filesystem và độ dài đường dẫn ảnh hưởng bảo mật/khả năng hoạt động |
| `control_path_dir` của Ansible | Thư mục chứa socket được Ansible tạo | Mặc định `~/.ansible/cp` cho `ansible.builtin.ssh` |
| `-C` của OpenSSH | Bật nén dữ liệu SSH | Có thể tiết kiệm băng thông nhưng dùng CPU; giữ cố định khi benchmark |

Theo tài liệu plugin `ansible.builtin.ssh`, cấu hình `ssh_args` mặc định là:

```ini
[ssh_connection]
ssh_args = -C -o ControlMaster=auto -o ControlPersist=60s
```

**Đừng mặc định copy cấu hình này vào mọi project rồi coi là tối ưu mới.** Trước tiên, kiểm tra Ansible đang dùng giá trị mặc định hay đã bị override ở môi trường làm việc. Cấu hình riêng chỉ hữu ích nếu cần điều chỉnh theo dữ liệu đo được hoặc tái lập behavior giữa runner.

### 3.2. `ControlPath` và thư mục socket

Ở Ansible hiện hành, khi không khai báo `control_path`, plugin tự sinh tên socket **dựa trên hash**; điều này giảm lỗi do đường dẫn Unix socket quá dài. Thư mục mặc định là `~/.ansible/cp`.

Ví dụ chỉ rõ vị trí private nếu runner có chính sách thư mục riêng:

```ini
# ansible.cfg — chọn thư mục socket thuộc riêng user/runner
[ssh_connection]
control_path_dir = ~/.ansible/cp
```

**Không** đặt socket dưới thư mục dùng chung cho nhiều người như `/tmp/shared-ssh` hoặc thư mục repository có quyền ghi công khai. Unix control socket có thể cho phép process của người có quyền truy cập socket **yêu cầu thêm session trên SSH connection đã xác thực**. Cần giới hạn quyền directory, tài khoản runner và vòng đời socket.

Ngoài ra, nếu `ssh_args` có `-o ControlPath=...`, tùy chọn đó có thể **ghi đè** lựa chọn `control_path` của Ansible. Khi cấu hình path tùy biến, nên giữ ngắn và bảo đảm duy nhất theo user/host/port; dùng giá trị hash mặc định của Ansible thường ít rủi ro hơn tự ghép tên.

### 3.3. Cái gì thực sự được dùng lại?

Multiplexing dùng lại **connection tới cùng máy đích với danh tính/điểm cuối phù hợp**. Nó không biến một master kết nối tới `web-01` thành kết nối tới `web-02`, cũng không làm 200 host dùng chung một TCP connection. Khi một playbook có nhiều task chạy nối tiếp trên từng host, lợi ích thường rõ hơn so với một playbook chỉ chạy một task trên mỗi host.

Đặt `ControlPersist` quá lâu cũng không mặc nhiên tốt hơn: master có thể tồn tại sau khi job kết thúc, giữ tài nguyên và kéo dài thời gian một kết nối xác thực còn được dùng lại. Trong runner CI chia sẻ giữa các job, cần tránh **cross-job socket reuse** ngoài ý muốn; sử dụng user/workspace cách ly, đường dẫn socket riêng nếu cần và chính sách dọn dẹp an toàn.

## 4. Pipelining: giảm các bước để thực thi module

Thông thường, một số module Ansible được chép/stage lên remote host trước khi chạy. Khi **pipelining** khả dụng, Ansible có thể chuyển module qua stdin của kênh thực thi SSH, giảm hoạt động truyền file module và những round trip liên quan.

```ini
# ansible.cfg — ví dụ bật có chủ đích sau khi đã thử nghiệm
[ssh_connection]
pipelining = True
```

Hoặc thiết lập chung bằng:

```ini
[defaults]
pipelining = True
```

Plugin SSH còn hỗ trợ `[connection] pipelining`. Chọn **một nơi khai báo chính** để tránh cấu hình chồng lấn khó kiểm tra. Các biến inventory như `ansible_ssh_pipelining` hoặc `ansible_pipelining` có thể override tùy theo precedence; khi debug, xem **giá trị hiệu lực trên host** chứ không chỉ xem một dòng trong file config.

| Tình huống | Có thể được lợi từ pipelining? | Giải thích |
|---|---|---|
| Nhiều task `ansible.builtin.ping`, `command`, `setup` dùng Python qua SSH | Có, tùy môi trường | Giảm các bước chuẩn bị/truyền module khi plugin hỗ trợ |
| Hàng trăm task ngắn trên host có độ trễ mạng cao | Thường đáng đo | Overhead mỗi lần gọi module lặp lại nhiều lần |
| Task `copy`/`template` gửi file dữ liệu | Lợi ích có giới hạn theo từng task | **Dữ liệu file thực sự vẫn phải được chuyển**; pipeline không loại bỏ mọi transfer |
| `raw` gọi lệnh SSH trực tiếp | Không theo cùng cơ chế staging module Python | Không nên kỳ vọng tăng tốc như tác vụ module tiêu chuẩn |
| `apt` chờ cập nhật package hoặc service restart chậm | Có thể không đáng kể | Thời gian thao tác thực tế chiếm phần lớn |
| `ansible_connection: local` | Không phải bài toán SSH multiplexing | Không có kết nối OpenSSH tới managed host |

**Cảnh báo với `ANSIBLE_KEEP_REMOTE_FILES`:** Ansible tài liệu hóa rằng nếu tùy chọn giữ lại file module trên remote được bật, pipelining **sẽ bị vô hiệu hóa**. Tùy chọn này hữu ích khi debug file module trong một số trường hợp nhưng không được bật cho benchmark và không nên giữ trên host production khi không cần.

### 4.1. Quyền `sudo` và `requiretty`

Pipelining có thể xung đột với privilege escalation. Một ví dụ được tài liệu Ansible nêu cụ thể là chính sách **`Defaults requiretty`** của `sudoers`, yêu cầu TTY cho một số lệnh sudo. Khi Ansible gửi module qua stdin, việc bắt buộc TTY có thể ngăn task được thực thi.

Nếu playbook chạy với `become: true`, hãy kiểm tra **trên host lab được phép** xem tài khoản automation có chính sách `sudo` tương thích hay không. Ví dụ về **một dòng cấu hình có thể cân nhắc** trong sudoers sau khi được đội bảo mật phê duyệt:

```text
# Ví dụ cho account lab cụ thể, KHÔNG áp dụng tự động cho toàn hệ thống
Defaults:ansible_lab !requiretty
```

Đây không phải chỉ thị bỏ kiểm soát xác thực hay cấp quyền sudo. Quản trị viên cần đánh giá hiệu lực các policy/overrides và sửa bằng `visudo` hoặc cơ chế quản lý sudoers phù hợp; **không bỏ `requiretty` toàn cục chỉ để tăng tốc**. Quyền sudo vẫn phải tuân thủ nguyên tắc tối thiểu, authentication và auditing.

Ngoài `requiretty`, cần xem quyền đọc/ghi temp directory, sự khác nhau giữa remote user và become user, môi trường Python trên managed node và các module/plug-in đặc thù. Nếu task become báo lỗi, bật pipelining **theo nhóm host đã xác minh** hoặc tắt lại để chẩn đoán, thay vì bỏ qua lỗi quyền.

## 5. Thiết kế lab đo hiệu năng có kiểm soát

Giả định có **hai máy Linux lab** với OpenSSH, Python tương thích với Ansible và user automation có SSH key được cấp phép. Địa chỉ IP sau đây thuộc dải `192.0.2.0/24` dành cho tài liệu, không phải đích có thể truy cập ngay.

```text
ansible-ssh-bench/
├── ansible.cfg
├── inventories/
│   └── lab/
│       └── hosts.yml
└── playbooks/
    ├── bench.yml
    └── become-check.yml
```

Inventory xác định host và connection plugin:

```yaml
# inventories/lab/hosts.yml
---
all:
  children:
    bench:
      hosts:
        lab-ssh-01:
          ansible_host: 192.0.2.21
        lab-ssh-02:
          ansible_host: 192.0.2.22
      vars:
        ansible_connection: ansible.builtin.ssh
        ansible_user: ansible_lab
```

Tài khoản `ansible_lab` là tên minh họa, phải thay bằng tài khoản có thật; kết nối dùng SSH key/agent được cấp quyền, với **host key verification đang bật**. Không đặt password hoặc private key trong file inventory plaintext. Nếu tài khoản cần xác thực bằng mật khẩu, dùng Ansible Vault/secret manager và phương án tương thích controller; ví dụ benchmark dùng key để tránh thời gian chờ prompt.

### 5.1. `ansible.cfg` cho baseline

```ini
# ansible.cfg — baseline rõ ràng cho phép so sánh
[defaults]
forks = 2
host_key_checking = True

[ssh_connection]
ssh_args = -C -o ControlMaster=auto -o ControlPersist=60s
control_path_dir = ~/.ansible/cp
pipelining = False
```

Đặt `forks = 2` vì lab có đúng hai host, nhằm giữ đồng thời hai host mà không thay đổi số lượng worker trong quá trình so sánh. Đây là **lựa chọn để benchmark**, không phải mức tối ưu chung cho production. Không thay đổi `forks`, `strategy`, `serial`, gathering, callback và số host giữa các lần đo ba phương án, nếu không bạn sẽ không biết cơ chế nào tạo khác biệt.

Từ gốc repo, kiểm tra đầu vào trước khi chạy:

```bash
ansible --version
ansible-config dump --only-changed
ansible-doc -t connection ansible.builtin.ssh
ansible-inventory -i inventories/lab/hosts.yml --graph
```

`ansible-config dump --only-changed` cho thấy các giá trị đã thay đổi so với mặc định. Để xem giá trị mặc định, dùng `ansible-config dump` hoặc `ansible-config list`, kết hợp `ansible --version` để xác định phiên bản đã cài. Lưu ý một số **inventory variables** có ưu tiên cao hơn config file; lệnh cấu hình ở controller không hiển thị đầy đủ mọi biến hiệu lực theo từng host.

## 6. Playbook benchmark: nhiều lệnh ngắn giống nhau

Muốn đánh giá chính **overhead SSH và module**, không nên benchmark bằng tác vụ tải package lớn hoặc cài database. Mẫu sau gọi `ansible.builtin.ping` 30 lần trên mỗi host. Module `ping` của Ansible **không phải ICMP ping**: nó kết nối và chạy một module kiểm tra Python ở host đích, do đó phù hợp quan sát overhead của việc gọi module qua SSH.

```yaml
# playbooks/bench.yml
---
- name: Đo overhead thực thi module qua SSH trên Linux lab
  hosts: bench
  gather_facts: false
  become: false

  tasks:
    - name: Gọi module ngắn lặp lại để đo connection overhead
      ansible.builtin.ping:
      loop: "{{ range(1, 31) | list }}"
      loop_control:
        label: "Lượt {{ item }}"
```

Các vòng lặp chỉ giúp tăng số lần gọi module; **đây không phải bài đo throughput của ứng dụng** và không đụng file cấu hình hay service. Thời gian controller format output, xử lý loop và lập lịch task cũng được tính, nên không thể dùng kết quả để khẳng định bao nhiêu mili giây trong đó là do SSH.

Trước khi benchmark, kiểm tra host và cú pháp:

```bash
ansible-playbook -i inventories/lab/hosts.yml playbooks/bench.yml --list-hosts
ansible-playbook -i inventories/lab/hosts.yml playbooks/bench.yml --syntax-check

# Kiểm tra kết nối cơ bản đến từng host lab đã cấp quyền
ansible -i inventories/lab/hosts.yml bench -m ansible.builtin.ping
```

Nếu chưa thể kết nối lab, **không có dữ liệu đo hợp lệ**. Không lấy kết quả chạy localhost/CI giả lập rồi suy ra cải thiện cho SSH tới máy Linux có latency thực tế.

## 7. So sánh A/B/C: tách tác dụng của multiplexing và pipelining

Để nhìn rõ từng cơ chế, so sánh ba cấu hình. Trong cả ba nhóm, giữ nguyên `-C`, inventory, playbook, `forks`, phiên bản Ansible, host và điều kiện mạng.

| Phương án | SSH multiplexing | Pipelining | Mục đích |
|---|---|---|---|
| **A** | Tắt | Tắt | Đo baseline **không reuse** kết nối |
| **B** | Bật `ControlMaster=auto`, `ControlPersist=60s` | Tắt | Cô lập lợi ích multiplexing |
| **C** | Bật như B | Bật | Đo thêm lợi ích pipelining trên nền multiplexing |

Trên Linux/macOS có GNU hoặc BSD shell, có thể ghi đè các giá trị **chỉ cho lần chạy** bằng biến môi trường. Ví dụ shell dưới đây dùng `/usr/bin/time -p`; kiểm tra đường dẫn `time` của controller nếu hệ điều hành đặt lệnh ở vị trí khác.

```bash
# A: không multiplexing, không pipelining
ANSIBLE_SSH_ARGS='-C -o ControlMaster=no -o ControlPersist=no' \
ANSIBLE_SSH_PIPELINING=false \
/usr/bin/time -p ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/bench.yml --forks 2

# B: multiplexing theo mặc định ssh plugin, pipelining tắt
ANSIBLE_SSH_ARGS='-C -o ControlMaster=auto -o ControlPersist=60s' \
ANSIBLE_SSH_PIPELINING=false \
/usr/bin/time -p ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/bench.yml --forks 2

# C: multiplexing bật và pipelining bật
ANSIBLE_SSH_ARGS='-C -o ControlMaster=auto -o ControlPersist=60s' \
ANSIBLE_SSH_PIPELINING=true \
/usr/bin/time -p ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/bench.yml --forks 2
```

`ANSIBLE_SSH_ARGS` **thay thế giá trị `ssh_args`**, không nối thêm tự động với `ssh_args` trong `ansible.cfg`. Vì vậy ví dụ đã giữ `-C` đồng nhất ở A/B/C để giảm biến nhiễu. Trong dự án có ProxyJump, port, identity file hoặc policy SSH riêng, cần giữ **các tham số đó giống nhau** cho cả ba phương án; không thay hostname, connection user hoặc SSH key khi đo.

`ANSIBLE_SSH_PIPELINING` là tùy chọn của SSH connection plugin, nhưng nếu `ansible_ssh_pipelining` đã được khai báo trong inventory thì biến đó có thể ghi đè cấu hình từ môi trường. Đảm bảo lab **không có override bất ngờ**, và dùng `-vvv` ở một lần chạy kiểm chứng riêng để xem cách Ansible gọi SSH.

### 7.1. Phân biệt cold run và warm run

`ControlPersist=60s` có thể để một master connection tồn tại qua các lần chạy. Vì vậy nếu chạy B rồi C ngay lập tức, C có thể hưởng lợi vì **kết nối đã ấm**. Nếu chạy C rồi B, thứ tự có thể đổi kết quả. Đo đúng cần phân biệt:

- **Cold run:** không có SSH master từ lần đo trước. Có thể dùng **thư mục `control_path_dir` riêng cho lượt đo**, với quyền `0700`, hoặc chờ master cũ thực sự kết thúc; không xóa socket đang hoạt động của job khác.
- **Warm run:** cố ý chạy khi master còn tồn tại để đo lợi ích reuse giữa các session gần nhau; đánh dấu rõ đó là lần đo ấm.

Nếu muốn mỗi lượt đo có control path riêng, tạo một thư mục private trong home của user lab và đặt biến `ANSIBLE_SSH_CONTROL_PATH_DIR` cho **cả B và C**, nhưng không tái sử dụng nó giữa các lần cold run. Ví dụ minh họa:

```bash
# Dùng tên khác nhau cho từng cold run (thay 01 bằng mã lượt chạy)
mkdir -m 700 -p "$HOME/.ansible/cp-bench-01"

ANSIBLE_SSH_CONTROL_PATH_DIR="$HOME/.ansible/cp-bench-01" \
ANSIBLE_SSH_ARGS='-C -o ControlMaster=auto -o ControlPersist=60s' \
ANSIBLE_SSH_PIPELINING=false \
/usr/bin/time -p ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/bench.yml --forks 2
```

Đây là một **lượt cold B minh họa**, chưa phải script tự động tổng hợp số liệu. Thư mục cần nằm trên filesystem hỗ trợ Unix sockets, có quyền private và path không quá dài. Khi dọn dẹp, chỉ xóa socket/thư mục của chính bài lab sau khi master đã kết thúc; **không dọn `~/.ansible/cp` toàn cục trên controller đang có job khác**.

### 7.2. Lấy mẫu và so sánh đúng cách

Không kết luận từ một phép đo. Mỗi cấu hình nên được lặp lại nhiều lần, ví dụ 5–10 lượt, đánh dấu cold/warm, đổi thứ tự theo vòng và ghi điều kiện mạng. Chọn **median** hoặc phân vị thay vì lấy một thời gian nhanh nhất.

| Lượt đo | Phương án | Cold/Warm | `real` (s) | `user` (s) | `sys` (s) | Số host | Lỗi |
|---|---|---|---|---|---|---|---|
| 1 | A | Cold | (điền sau đo) | ... | ... | 2 | 0 |
| 2 | B | Cold | (điền sau đo) | ... | ... | 2 | 0 |
| 3 | C | Cold | (điền sau đo) | ... | ... | 2 | 0 |
| 4 | B | Warm | (điền sau đo) | ... | ... | 2 | 0 |
| 5 | C | Warm | (điền sau đo) | ... | ... | 2 | 0 |

Số liệu trong bảng để **trống có chủ đích**, vì không có thiết bị lab hay lần chạy benchmark thực sự trong bài này. Với thời gian median của A, B, C, có thể tính:

```text
Lợi ích tương đối của B so với A (%) = 100 × (T_A - T_B) / T_A
Lợi ích bổ sung của C so với B (%) = 100 × (T_B - T_C) / T_B
Tăng tốc tổng thể A → C (lần)      = T_A / T_C
```

Nếu `T_C` gần `T_B` trong phạm vi độ biến động, điều đó có thể nghĩa là pipelining ít lợi ích trong workload hoặc đang không thực sự được bật. Nếu `T_B` nhanh hơn rõ rệt nhưng C không khác B, đừng tự động kết luận pipelining bị lỗi: hãy xem số lần chuyển module, loại task và logs, sau đó thử với workload khác.

## 8. Xem Ansible đã dùng multiplexing/pipelining hay chưa

### 8.1. Kiểm tra nguồn config

```bash
# Chạy tại root repo, xác minh file config và phiên bản đang dùng
ansible --version
ansible-config dump --only-changed

# Tra tên cấu hình và default trên phiên bản cài tại controller
ansible-config list
ansible-doc -t connection ansible.builtin.ssh
```

`ansible --version` thường nêu vị trí file `ansible.cfg` đang được sử dụng. Nếu khác kỳ vọng, kiểm tra `ANSIBLE_CONFIG`, thư mục làm việc và biến môi trường CI. Ansible tránh tự nạp `ansible.cfg` ở thư mục có quyền ghi công khai vì lý do an ninh; đừng tắt bảo vệ này bằng cách đặt file config ở workspace không đáng tin cậy.

### 8.2. Bật log chi tiết trên lab

```bash
# Chỉ dùng verbose trên lab với input không chứa secrets
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/bench.yml --limit lab-ssh-01 -vvv
```

Với OpenSSH connection plugin, log verbose có thể hiển thị các SSH options như `ControlMaster`, `ControlPersist`, `ControlPath` và thông tin tạo session. So sánh thứ tự command/transfer khi thay đổi pipelining để nhận biết số bước SSH/SFTP giảm hay không. Tuy nhiên, **không nên dựa vào một chuỗi log duy nhất**: output chi tiết và cách triển khai module thay đổi theo phiên bản `ansible-core`.

Không dùng `-vvv` mặc định cho production hay CI có secrets: kết quả task, tham số và thông tin đường dẫn có thể nhạy cảm. `no_log: true` giúp giảm rủi ro với task nhạy cảm nhưng không thay thế phân quyền log và bảo vệ controller.

### 8.3. Chỉ đo overhead SSH khi có đủ dữ liệu

Một benchmark đơn giản không phân tách được hoàn toàn:

- Latency mạng TCP/SSH.
- Thời gian SSH authentication.
- Thời gian Ansible template module argument, callback/output và orchestration.
- Thời gian Python khởi chạy và thực thi trên host.
- Thời gian `sudo` hoặc chờ I/O remote.

Để quyết định tối ưu ở production, cần so sánh cả **playbook thật** với representative workload, không chỉ `ping` lặp. Có thể đo per-task timing bằng callback phù hợp như `ansible.posix.profile_tasks` **nếu collection đã cài và được cấu hình đúng**, nhưng không tự suy ra rằng callback đó nằm trong `ansible-core`. Các kết quả đo phải có bối cảnh số host, forks, tỉ lệ task ngắn/dài, đường truyền, EE/controller và trạng thái SSH master.

## 9. Bật pipelining theo nhóm host thay vì toàn bộ hệ thống

Khi đã xác minh host Linux hỗ trợ, có thể bật thông qua **inventory variables** tại nhóm được chọn thay vì áp dụng trên toàn bộ controller:

```yaml
# inventories/lab/group_vars/pipeline_ready.yml
---
ansible_ssh_pipelining: true
```

Với inventory YAML, nhóm `pipeline_ready` cần được định nghĩa và chứa những host **đã được kiểm tra policy**, ví dụ:

```yaml
# Ví dụ một inventory lab mở rộng, dùng thay hosts.yml khi thực hành nhóm
---
all:
  children:
    pipeline_ready:
      hosts:
        lab-ssh-01:
          ansible_host: 192.0.2.21
    pipeline_pending:
      hosts:
        lab-ssh-02:
          ansible_host: 192.0.2.22
  vars:
    ansible_connection: ansible.builtin.ssh
    ansible_user: ansible_lab
```

`group_vars/pipeline_ready.yml` phải nằm **cạnh nguồn inventory** (`inventories/lab/group_vars/`) hoặc vị trí group vars hợp lệ mà Ansible sẽ nạp. Nếu có `ansible_ssh_pipelining` ở `host_vars` hay `-e`, precedence có thể khác. Đừng cố bật bằng `ANSIBLE_SSH_PIPELINING=true` trong môi trường rồi bỏ qua thực tế rằng inventory có thể ghi đè tùy chọn đó.

Đối với production, quản lý thay đổi này trong Git, yêu cầu review và kiểm thử `become`, filesystem, các module quan trọng. Nếu host mới chưa được đánh giá, giữ nó ngoài nhóm `pipeline_ready` đến khi kiểm tra đạt.

## 10. Kiểm tra `become` và sudo trước khi triển khai rộng

Một bài kiểm tra nhỏ trên host Linux lab có quyền sudo đã được cấp:

```yaml
# playbooks/become-check.yml
---
- name: Kiểm tra kết nối SSH và quyền become trên lab
  hosts: bench
  gather_facts: false

  tasks:
    - name: Xác nhận Ansible chạy dưới tài khoản đăng nhập
      ansible.builtin.command: id -un
      changed_when: false
      register: login_identity

    - name: Xác nhận quyền sudo theo chính sách đã cấp
      ansible.builtin.command: id -u
      become: true
      changed_when: false
      register: become_uid

    - name: Báo kết quả kiểm tra không chứa secrets
      ansible.builtin.assert:
        that:
          - login_identity.stdout | length > 0
          - become_uid.stdout == '0'
        fail_msg: 'Không có quyền sudo root như lab mong đợi'
```

Đây là **bài kiểm tra lab yêu cầu account đã được phép become root**, không phải lời khuyên cấp root cho mọi automation. Nếu tổ chức dùng `sudo` sang service account khác thay vì root, thay assertion theo chính sách phù hợp. Bảo vệ `become_password` bằng Vault/credential injection nếu cần, không đưa vào YAML plaintext hoặc đối số shell.

Chạy kiểm tra với pipelining tắt trước, rồi bật trên **một host được phép** để xem kết quả:

```bash
# Sử dụng account lab đã có quyền sudo hợp lệ
ANSIBLE_SSH_PIPELINING=false \
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/become-check.yml --limit lab-ssh-01

# Sau khi đã kiểm tra sudoers/requiretty và quyền của account
ANSIBLE_SSH_PIPELINING=true \
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/become-check.yml --limit lab-ssh-01
```

Nếu pipelining=true lỗi nhưng false hoạt động, kiểm tra log `sudo`, policy `requiretty`, quyền TTY, plugin `become`, cài đặt Python và biến inventory có override. Không kết luận chỉ bằng việc tăng timeout SSH hoặc bỏ xác thực host key. **Không tự động sửa `/etc/sudoers` trong bài thử**; mọi thay đổi policy cần được phê duyệt và thử riêng.

## 11. Những trường hợp không nên bật hoặc không nên tối ưu theo cách này

| Tình huống | Rủi ro | Cách tiếp cận hợp lý |
|---|---|---|
| Host bắt buộc `sudo requiretty` theo chính sách tổ chức | Pipelining có thể xung đột và task become thất bại | Giữ pipelining tắt hoặc phối hợp đánh giá policy; không tự nới quyền |
| Controller dùng `paramiko` hoặc connection plugin khác | Tùy chọn OpenSSH ControlMaster có thể không áp dụng | Kiểm tra tài liệu plugin thực tế, đừng copy `ssh_args` vô điều kiện |
| Windows host dùng WinRM/PSRP | Không sử dụng OpenSSH plugin theo mẫu | Tối ưu phương thức kết nối Windows theo tài liệu tương ứng |
| Thiết bị mạng dùng `network_cli`/`httpapi` | Sử dụng cơ chế persistent connection khác | Đo và chỉnh `persistent_*`/timeout theo plugin tương ứng |
| Remote task chủ yếu tải/cài package lâu | Thời gian xử lý thực tế là phần lớn | Tối ưu cache, package repo, facts, task dependencies trước |
| Chạy đồng thời quá nhiều fork | Controller/SSH server quá tải, `MaxSessions` hoặc file descriptor bị giới hạn | Điều chỉnh `forks`, `serial`, SSHD và giới hạn hạ tầng theo phép đo |
| `keep_remote_files` đang bật | Vô hiệu hóa pipelining, có thể lưu module tạm ngoài ý muốn | Chỉ giữ file để debug khi có chủ đích, tắt sau khi hoàn tất |
| Control socket nằm trong thư mục dùng chung | Nguy cơ bị truy cập hoặc tái sử dụng phiên đã xác thực | Chuyển sang private dir, bảo vệ quyền và dùng runner cô lập |
| SSH qua jump host/ProxyCommand | Thêm độ trễ/transport phức tạp; kết quả có thể lệch | Giữ các SSH args giống nhau giữa A/B/C; không tự tắt các kiểm soát an ninh |

### 11.1. Không tắt kiểm tra host key chỉ để benchmark nhanh

Lần đầu SSH tới host mới có thể mất thời gian vì quản lý host key, nhưng **không** dùng `ANSIBLE_HOST_KEY_CHECKING=False` hoặc `StrictHostKeyChecking=no` để giảm chi phí benchmark. Chuẩn bị `known_hosts` đáng tin cậy từ hệ thống quản lý khóa theo quy trình và giữ **cùng tình trạng trust store** giữa các lần chạy. Kết nối tới nhầm host là rủi ro lớn hơn mọi cải thiện vài giây.

### 11.2. Cẩn thận với SSH compression và port forwarding

Plugin SSH hiện hành ghi chú rằng kết hợp `LocalForward`/`-L` với mặc định `-C` có thể dẫn tới cấu hình không an toàn. Nếu dự án dùng port forwarding, đánh giá riêng an ninh SSH và cân nhắc không dùng `-C` theo hướng dẫn; **không lấy ví dụ benchmark có `-C` rồi sao chép nguyên cho mọi SSH tunnel**. Để đo A/B/C công bằng, tất cả phương án phải dùng một chính sách nén/forwarding như nhau.

## 12. Tối ưu tổng thể: đừng nhầm bottleneck với SSH

Trong dự án thực, thời gian playbook còn chịu tác động của nhiều thiết kế khác:

| Biện pháp | Khi có ích | Điều phải kiểm tra |
|---|---|---|
| `gather_facts: false` nếu không cần facts | Playbook không sử dụng thông tin hệ điều hành/host | Các biến `ansible_facts` hoặc magic vars vẫn được dùng ở đâu? |
| `forks` phù hợp controller/host | Nhiều host độc lập, task tương đối ngắn | SSH server quá tải, CPU, RAM, network và rate limit |
| `serial` hợp lý | Rolling deployment cần an toàn dịch vụ | Giới hạn batch có thể tăng tổng thời gian nhưng giảm rủi ro downtime |
| Tránh task trùng và loop lồng nhau không cần thiết | Có nhiều lần round trip nhỏ lặp lại | Có thể gom bằng module chuyên dụng hoặc xử lý dữ liệu local không? |
| Sử dụng roles và handlers đúng cách | Cấu hình nhiều máy nhất quán, restart có điều kiện | Idempotency, handler không bị trigger vô ích |
| Facts caching khi cần | Cùng facts được dùng nhiều playbook | TTL, độ tươi dữ liệu, thông tin nhạy cảm và invalidation |
| Pipelining trên host đã xác minh | Workload có nhiều module SSH ngắn | Policy become, loại module, host/connection plugin |
| SSH multiplexing và ControlPersist phù hợp | Nhiều phiên SSH liên tiếp tới cùng host | Socket quyền riêng, cold/warm, vòng đời master |

**Nhanh hơn không đồng nghĩa tốt hơn** nếu đổi lại là chạy song song trên host không đủ tài nguyên, vượt quá giới hạn database hay thiếu health check. Đối với triển khai ứng dụng hoặc thay đổi nhiều máy quan trọng, `serial: 1` và việc chờ kiểm tra sức khỏe có thể là lựa chọn đúng dù wall-clock time tăng.

## 13. Quy trình quyết định để đưa tối ưu vào production

```mermaid
flowchart TD
    A[Đo baseline của playbook và tập host thực tế] --> B[Kiểm tra plugin SSH và giá trị config hiệu lực]
    B --> C{Đã bật multiplexing?}
    C -->|Chưa| D[Thử ControlMaster/ControlPersist trên lab]
    C -->|Rồi| E[Đo pipelining có và không]
    D --> E
    E --> F[Kiểm tra become/sudo, policy, modules]
    F --> G{Có cải thiện đáng tin và không phát sinh lỗi?}
    G -->|Không| H[Giữ cấu hình cũ, điều tra bottleneck khác]
    G -->|Có| I[Bật theo host group đã kiểm chứng]
    I --> J[Rollout theo batch, quan sát lỗi và thời gian]
    J --> K[Hậu kiểm, giữ phương án rollback]
```

Thực hiện theo thứ tự:

1. **Ghi baseline:** cùng phiên bản Ansible, cùng số host, cùng `forks`, inventories, credentials và playbook; lưu median wall time và tỉ lệ lỗi.
2. **Xác nhận current config:** vì `ControlMaster=auto` đã thường có sẵn, có thể chưa cần thay gì ở multiplexing; đo mới biết.
3. **Đo thử ở lab:** A/B/C, ghi cold/warm và kiểm tra task có thực sự áp dụng pipelining hay không.
4. **Kiểm thử quyền và tính đúng:** nhất là `become`, sudo, module file transfer, tasks sử dụng secrets và callback/logs.
5. **Đưa vào một nhóm nhỏ staging:** kiểm tra không xuất hiện connection reset, socket permissions, sudo error hoặc file descriptor pressure.
6. **Mở rộng có kiểm soát:** rollout theo loại OS/SSH server/role, có cách quay lại `pipelining: false` hoặc `ssh_args` cũ nhanh chóng.
7. **Theo dõi định kỳ:** kết quả có thể thay đổi khi cập nhật OpenSSH, `ansible-core`, EE image, runner và chính sách SSH của tổ chức.

## 14. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và sửa |
|---|---|---|
| Bật `ControlMaster` nhưng thời gian không giảm | Plugin đã bật mặc định, workload chỉ có một task/host, hoặc SSH handshake chiếm ít thời gian | Đọc `ssh_args` hiệu lực, so sánh A/B và profile task thật |
| `Control socket connect ... No such file` | Master đã hết hạn, path cũ hoặc thư mục socket không tồn tại | Để Ansible tái tạo socket, kiểm tra `control_path_dir` và quyền thư mục |
| `ControlPath too long` hoặc lỗi Unix socket | Socket path vượt giới hạn OS | Dùng hash mặc định của Ansible, đặt thư mục path ngắn trong home private |
| `Permission denied` khi dùng socket | Socket/directory sai owner/mode hoặc nhiều user dùng chung | Tách runner/user, sửa ownership và mode; không dùng directory world-writable |
| `mux_client_request_session` / `Broken pipe` | Master cũ, server ngắt phiên, giới hạn session hoặc socket stale | Kiểm tra SSH debug, thời gian ControlPersist, server logs và dọn riêng socket không còn hoạt động |
| Pipelining bật nhưng không thấy nhanh hơn | Nhiều task copy/template, package dài, hoặc bị override/tắt | Xem loại task, inventory vars, `keep_remote_files`, verbose log và per-task timing |
| Task `become` lỗi chỉ khi pipelining | `sudo requiretty` hoặc policy quyền không tương thích | Thử trên lab, kiểm tra sudoers/GPO Linux và quyền; tắt pipelining với nhóm chưa đủ điều kiện |
| SSH disconnect khi tăng `forks` | Quá tải connection/channel, `MaxStartups`/`MaxSessions`, CPU/FD | Đo concurrency, xem server journal và giảm forks; không bỏ host key validation |
| Controller CI khác laptop | `ANSIBLE_CONFIG`, EE image, SSH client, collection hoặc control socket dir khác | So sánh `ansible --version`, `ansible-config dump`, inventory và SSH args/paths thực tế |
| Chỉ lần chạy B đầu chậm, các lần sau nhanh | Cold connection rồi master còn tồn tại | Tách cold/warm, random hóa thứ tự và tạo control path riêng cho cold |
| Bench `ping` nhanh nhưng deploy thật vẫn chậm | Workload thật chủ yếu thao tác hệ thống dài | Đo playbook production-like với host lab, tối ưu bottleneck thật |
| Cài đặt `ANSIBLE_KEEP_REMOTE_FILES` làm khác kết quả | Pipelining được vô hiệu hóa | Tắt cơ chế giữ module tạm sau khi debug và benchmark lại |

## 15. Bài tập thực hành

### Bài 1 — Khảo sát cấu hình đang dùng

Trên controller lab, thực hiện `ansible --version`, `ansible-config dump --only-changed`, `ansible-doc -t connection ansible.builtin.ssh`. Hãy trả lời:

- `ssh_args` hiệu lực của bạn là gì? Còn mặc định `ControlMaster=auto`, `ControlPersist=60s` hay không?
- `pipelining` đang bật hay tắt, do file config, environment hay inventory vars ảnh hưởng?
- Ansible đang dùng đúng `ansible.cfg` mà bạn nghĩ hay một file khác?

**Gợi ý:** không chỉ nhìn `ansible.cfg`; dùng thông tin từ controller và inventory để giải thích precedence. Nếu đang chạy qua Execution Environment, việc cài module/SSH client trên host ngoài container có thể không tác động tới runtime trong EE.

### Bài 2 — Benchmark A/B/C

Chuẩn bị hai Linux lab theo mục 5, chạy `bench.yml` bằng ba phương án ở mục 7. Đo mỗi phương án ít nhất năm lượt, tách cold/warm, ghi thời gian median. Tính tỉ lệ cải thiện B so với A và C so với B. Trong báo cáo, chỉ kết luận dựa trên **số liệu thực đo của lab**, không chép thời gian giả từ tài liệu khác.

### Bài 3 — Đánh giá một tác vụ `become`

Sử dụng `become-check.yml` trên một host lab đã có chính sách sudo rõ ràng. Kiểm tra khi pipelining tắt và khi bật. Nếu hai trường hợp khác kết quả, tìm chính sách `sudo requiretty` hoặc biến cấu hình trước khi đề xuất sửa. **Không chỉnh sudoers ngoài phạm vi lab được cấp phép**.

### Bài 4 — Phân loại bottleneck

Một playbook có 30 task `ansible.builtin.ping`, 2 task tải package lớn và 1 task chờ service khởi động. Bạn sẽ kỳ vọng SSH multiplexing và pipelining tối ưu những task nào nhất? Tại sao việc tổng thời gian chỉ giảm ít không nhất thiết chứng tỏ cấu hình bị sai?

**Đáp án định hướng:** module ngắn gọi lặp lại có nhiều overhead trên mỗi lần thực thi; các tác vụ dài bị chi phối bởi I/O hoặc service. Khi task dài chiếm phần lớn wall time, giảm overhead SSH vẫn có thể là cải thiện nhỏ xét trên toàn playbook.

### Bài 5 — Lập phương án rollout production

Một đội vận hành quản lý 150 Linux host thuộc ba nhóm: host không dùng become, host dùng sudo không yêu cầu TTY, và host có `Defaults requiretty` bắt buộc. Hãy đề xuất nhóm inventory đủ điều kiện bật pipelining, thứ tự thử nghiệm, chỉ số cần ghi và phương án rollback. Giải thích vì sao **không bật một giá trị toàn cục ngay lập tức** khi host có chính sách khác nhau.

## 16. Checklist trước khi tối ưu nhiều máy

- [ ] Đã xác nhận `ansible.builtin.ssh`/native OpenSSH là connection plugin thực tế của nhóm host.
- [ ] Đã kiểm tra mặc định SSH multiplexing thay vì giả định chưa bật.
- [ ] `ControlMaster`, `ControlPersist`, `ControlPath` và `ssh_args` có hiệu lực đúng, không bị override bất ngờ.
- [ ] Control socket nằm trong directory private, có vòng đời phù hợp và không dùng chung giữa các job/user không tin cậy.
- [ ] Pipelining chỉ được bật sau khi kiểm tra `become`, `sudo requiretty`, Python và module thực tế.
- [ ] Không bật `keep_remote_files` khi kỳ vọng tối ưu bằng pipelining.
- [ ] Benchmark cùng host, cùng số task, cùng forks/SSH args, có nhiều lượt đo và phân biệt cold/warm.
- [ ] Tốc độ được đánh giá cùng tỉ lệ lỗi, quyền truy cập, tính đúng và tác động production.
- [ ] Không tắt host key checking, không nới lỏng sudoers toàn cục và không đưa secrets vào log để tăng tốc.
- [ ] Tối ưu được rollout theo nhóm nhỏ, quan sát và có phương án trở về cấu hình trước.

## Tài liệu tham khảo chính thức

- [Ansible — `ansible.builtin.ssh` connection plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ssh_connection.html): `ssh_args`, ControlMaster/ControlPersist, `control_path_dir`, `pipelining`, `host_key_checking` và tùy chọn override.
- [Ansible — Connection methods and details](https://docs.ansible.com/projects/ansible/latest/user_guide/connection_details.html): OpenSSH ControlPersist, Paramiko, remote user và phương thức kết nối.
- [Ansible — Configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `ANSIBLE_PIPELINING`, `ANSIBLE_KEEP_REMOTE_FILES`, `forks`, precedence và độ an toàn của `ansible.cfg`.
- [Ansible — `ansible-config`](https://docs.ansible.com/projects/ansible/latest/cli/ansible-config.html): kiểm tra cấu hình hiệu lực và nguồn cấu hình.
- [Ansible — Privilege escalation (become)](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html): cơ chế sudo, user và giới hạn quyền.
- [Ansible — Strategies and more controls](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): `forks`, `serial`, strategy và ảnh hưởng tới mức đồng thời.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): kiểm tra thay đổi mà không triển khai thật, cùng các giới hạn cần lưu ý.
