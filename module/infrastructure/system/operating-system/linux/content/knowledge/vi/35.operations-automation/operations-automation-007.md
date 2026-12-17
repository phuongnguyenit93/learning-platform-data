# Giới thiệu Ansible để quản lý nhiều máy Ubuntu

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt máy điều khiển, máy được quản lý, inventory, module và playbook.
- Dùng Ansible kiểm tra hai máy Ubuntu trong một mạng lab được phép quản trị.
- Áp dụng một trạng thái tệp đơn giản, thử trên một máy trước và kiểm tra tính lặp an toàn.

Trong quản trị Linux, thao tác đúng trên một máy chưa đủ: cấu hình cần nhất quán và có thể kiểm chứng trên cả nhóm. Ansible giúp biến các thao tác lặp lại thành nội dung tự động hóa có thể lưu cùng mã nguồn. Bài này chỉ thực hành với một tệp trong thư mục cá nhân, không đổi mạng, dịch vụ, nhân Linux hay nâng cấp bản LTS.

## 1. Ansible giải quyết vấn đề gì?

Giả sử nhiều máy Ubuntu cần cùng một cấu hình. Đăng nhập SSH từng máy dễ dẫn tới bỏ sót máy, gõ khác tham số hoặc không nhớ đã sửa gì. Một vòng lặp SSH có thể gửi lệnh, nhưng bản thân vòng lặp không mô tả trạng thái mong muốn hay cách nhận biết cấu hình đã đúng.

Với Ansible, người quản trị xác định **máy đích** và **trạng thái cần đạt**. Playbook lưu các tác vụ có thứ tự, có thể dùng lại để triển khai hoặc đối chiếu cấu hình. Đây là công cụ hỗ trợ vận hành, không thay thế việc hiểu Linux và tác động của thay đổi. Xem [tổng quan playbook chính thức](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html).

### Mô hình điều khiển

```text
Máy điều khiển Ubuntu
  Ansible + inventory + playbook
             |
             | SSH, bằng tài khoản được cấp quyền
             +----> Ubuntu lab 01
             +----> Ubuntu lab 02
```

- **Control node**: máy cài và chạy Ansible.
- **Managed node**: máy nhận các tác vụ.
- Với Ubuntu trong bài này, máy đích cần SSH và Python tương thích. Không cần cài Ansible hay một dịch vụ Ansible chạy thường trực trên từng máy đích.

“Agentless” không có nghĩa là không cần phần mềm nền tảng, tài khoản hoặc quyền truy cập. Phiên bản Python được hỗ trợ phụ thuộc phiên bản `ansible-core`; kiểm tra tổ hợp thực tế khi chuẩn bị lab. Nguồn: [Installing Ansible, yêu cầu cho các node](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html).

### Các khái niệm cần nhớ

| Khái niệm | Vai trò |
|---|---|
| Inventory | Danh sách máy, nhóm máy và biến liên quan |
| Module | Đơn vị chức năng thực hiện một thao tác |
| Task | Một lần gọi module với các tham số |
| Play | Gắn một nhóm máy với danh sách task |
| Playbook | Tệp YAML chứa một hoặc nhiều play |

Tên đầy đủ như `ansible.builtin.copy` xác định collection và module, tránh nhầm với module trùng tên. Dùng lệnh `ansible` cho một tác vụ nhanh; dùng `ansible-playbook` cho quy trình cần lưu và tái sử dụng. Xem [cấu trúc playbook](https://docs.ansible.com/projects/ansible/latest/getting_started/get_started_playbook.html) và [lệnh ad hoc](https://docs.ansible.com/projects/ansible/latest/command_guide/intro_adhoc.html).

### Trạng thái mong muốn và tính idempotent

Một task quản lý tệp nên nói “tệp này có nội dung và quyền như sau”, thay vì “luôn ghi thêm dòng này”. Khi trạng thái đã đúng, module phù hợp không cần thay đổi nữa. Đó là tính **idempotent**: chạy lại với cùng đầu vào không tiếp tục tạo ra thay đổi không cần thiết.

Đặc tính này phụ thuộc module và cách viết task. Một playbook chứa các lệnh tùy ý không tự nhiên trở nên idempotent chỉ vì được viết bằng YAML. Trong lab, nội dung tệp được giữ cố định để kiểm tra điều này. Nguồn: [desired state và idempotency](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_intro.html#desired-state-and-idempotency).

## 2. Chuẩn bị một lab có phạm vi rõ ràng

### Tình huống thực hành duy nhất

Bạn quản lý hai máy ảo Ubuntu trong mạng lab riêng và muốn tạo cùng một tệp ghi chú. Các địa chỉ dưới đây chỉ là dữ kiện mẫu; thay bằng địa chỉ **của hai máy bạn sở hữu hoặc được phép quản trị**. Không chạy lên máy sản xuất hoặc địa chỉ chưa xác minh.

| Thành phần | Dữ kiện của lab |
|---|---|
| Máy điều khiển | Ubuntu có quyền cài gói bằng APT |
| Máy đích thứ nhất | Alias `ubuntu_01`, IP mẫu `192.168.56.21` |
| Máy đích thứ hai | Alias `ubuntu_02`, IP mẫu `192.168.56.22` |
| Tài khoản SSH | `ops` có sẵn trên cả hai máy đích |
| Python máy đích | `/usr/bin/python3`, tương thích với Ansible đang dùng |
| Thay đổi được phép | Tạo `ansible-ops007.txt` trong home của `ops`, quyền `0600` |
| Không thực hiện | Sudo trên máy đích, sửa SSH, mở firewall, cài dịch vụ hoặc reboot |

Trước khi bắt đầu, xác nhận tệp đích **chưa tồn tại** trên cả hai máy. Nếu đã có, dừng và chọn một tên lab mới, cập nhật nhất quán các đường dẫn trong bài. Không dùng bài tập để ghi đè tệp có sẵn.

### Cài Ansible trên máy điều khiển

Lab chọn gói từ kho Ubuntu đã được tổ chức cho phép sử dụng, không tự thêm PPA. Chạy trên **máy điều khiển**:

```bash
sudo apt update
apt-cache policy ansible
```

Chỉ tiếp tục nếu có phiên bản `Candidate` từ nguồn bạn tin cậy:

```bash
sudo apt install ansible
ansible --version
ansible-doc ansible.builtin.copy
```

`apt update` cập nhật chỉ mục, không nâng cấp toàn bộ hệ điều hành. Đọc danh sách gói và xác nhận cài đặt. Nếu không có candidate, kiểm tra cấu hình kho của bản Ubuntu đang dùng, không chép ngẫu nhiên lệnh thêm kho.

Gói trong kho Ubuntu không nhất thiết trùng bản mới nhất trên trang Ansible. Dùng `ansible-doc` để xem tài liệu tương ứng với bản đã cài. Tài liệu Ansible cũng mô tả lựa chọn PPA, nhưng đó là một quyết định nguồn gói riêng, ngoài lab này. Nguồn: [quản lý gói Ubuntu](https://ubuntu.com/server/docs/how-to/software/package-management/) và [các cách cài theo bản phân phối](https://docs.ansible.com/projects/ansible/latest/installation_guide/installation_distros.html#installing-ansible-on-ubuntu).

### Kiểm tra SSH trước Ansible

Public key của người vận hành phải được cấp phép sẵn cho tài khoản `ops`. Private key nằm trên máy điều khiển, không đưa vào inventory hoặc Git. Nếu khóa có mật khẩu bảo vệ, dùng SSH agent theo quy trình của môi trường.

Từ máy điều khiển, thử từng máy:

```bash
ssh ops@192.168.56.21 'id -un; python3 --version; printf "%s\n" "$HOME"'
ssh ops@192.168.56.22 'id -un; python3 --version; printf "%s\n" "$HOME"'
```

Kỳ vọng: đúng người dùng `ops`, có Python 3 và đúng home của tài khoản. Lần kết nối đầu cần đối chiếu fingerprint khóa máy chủ với nguồn tin cậy, chẳng hạn console máy ảo, trước khi chấp nhận.

Ansible bật kiểm tra host key mặc định. Không tắt kiểm tra này để “chữa” lỗi kết nối; nếu khóa thay đổi, xác minh nguyên nhân trước. SSH hoạt động độc lập là điều kiện cần để chẩn đoán Ansible có ý nghĩa. Nguồn: [kết nối, SSH key và host key checking](https://docs.ansible.com/projects/ansible/latest/inventory_guide/connection_details.html).

## 3. Khai báo đúng hai máy bằng inventory

Tạo một thư mục mới dành riêng cho lab trên máy điều khiển, rồi tạo hai tệp văn bản:

```text
ansible-ops007/
├── inventory.ini
└── site.yml
```

Tất cả lệnh Ansible bên dưới được chạy từ thư mục này. Nội dung `inventory.ini`:

```ini
[ubuntu_lab]
ubuntu_01 ansible_host=192.168.56.21
ubuntu_02 ansible_host=192.168.56.22

[ubuntu_lab:vars]
ansible_user=ops
ansible_python_interpreter=/usr/bin/python3
```

- `ubuntu_01` và `ubuntu_02` là tên Ansible dùng trong kết quả; không bắt buộc trùng hostname hệ điều hành.
- `ansible_host` là địa chỉ kết nối thực.
- `ubuntu_lab` là nhóm máy để chọn phạm vi.
- Các biến dưới `[ubuntu_lab:vars]` áp dụng chung cho thành viên nhóm.

Chỉ định `-i inventory.ini` trong từng lệnh giúp tránh vô tình dùng inventory mặc định của máy điều khiển. Với hệ thống thật, tách inventory lab và production. Xem [hướng dẫn inventory và biến kết nối](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html).

Kiểm tra cấu trúc và tập máy sẽ chạy:

```bash
ansible-inventory -i inventory.ini --graph
ansible ubuntu_lab -i inventory.ini --list-hosts
```

Danh sách phải có đúng `ubuntu_01` và `ubuntu_02`. Sau đó kiểm tra khả năng chạy module:

```bash
ansible ubuntu_lab -i inventory.ini -m ansible.builtin.ping
```

Kỳ vọng mỗi máy trả `SUCCESS` và `"ping": "pong"`. Đây **không phải ICMP ping**. Module kiểm tra đăng nhập và khả năng sử dụng Python trên máy đích, nên ICMP thành công không đảm bảo lệnh này thành công. Nguồn: [xây dựng inventory](https://docs.ansible.com/projects/ansible/latest/getting_started/get_started_inventory.html) và [module ping](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ping_module.html).

## 4. Viết playbook quản lý tệp lab

Nội dung đầy đủ của `site.yml`:

```yaml
---
- name: Quan ly tep ghi chu lab tren Ubuntu
  hosts: ubuntu_lab
  gather_facts: true
  become: false

  tasks:
    - name: Bao dam tep lab co noi dung va quyen mong muon
      ansible.builtin.copy:
        dest: "{{ ansible_facts['user_dir'] }}/ansible-ops007.txt"
        content: |
          Managed by Ansible - Linux operations lab 007.
        mode: '0600'
```

Giải thích các lựa chọn:

- `hosts` chọn nhóm đã khai báo; không chọn `all`.
- `gather_facts` thu thập thông tin máy đích. `ansible_facts['user_dir']` lấy home của người dùng thực thi, thay vì giả định mọi máy đều có cùng đường dẫn.
- `become: false` giữ quyền tài khoản SSH trong lab.
- `copy` tạo hoặc điều chỉnh nội dung tệp và quyền truy cập.
- `content: |` là văn bản nhiều dòng; dòng nội dung kết thúc bằng newline.
- `mode: '0600'` được viết dưới dạng chuỗi: chỉ chủ tệp được đọc và ghi.

Facts là dữ liệu về **máy đích**, không phải tự động lấy từ máy điều khiển. Cú pháp `{{ ... }}` là biểu thức được Ansible đánh giá cho từng máy. Xem [facts](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html), [tham số copy](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html) và [cú pháp YAML](https://docs.ansible.com/projects/ansible/latest/reference_appendices/YAMLSyntax.html).

Không nhầm **tài khoản kết nối** với **tài khoản thực thi sau nâng quyền**. Khi quản lý cấu hình hệ thống bằng sudo, `become: true` có thể cần thiết, nhưng tài khoản SSH vẫn phải được cấp quyền phù hợp trên máy đích. Chạy `sudo ansible-playbook` trên máy điều khiển không tự cấp quyền quản trị trên máy đích. Lab không cần nâng quyền. Nguồn: [privilege escalation: become](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html).

## 5. Kiểm tra, thử một máy rồi áp dụng cả nhóm

### Bước 1: Kiểm tra cú pháp và phạm vi

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
```

Cú pháp hợp lệ chưa chứng minh SSH, quyền hay đường dẫn đều đúng. Danh sách máy phải vẫn có đúng hai máy lab. Các tùy chọn này được mô tả trong [CLI ansible-playbook](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html).

### Bước 2: Dự đoán thay đổi trên một máy

```bash
ansible-playbook -i inventory.ini site.yml --check --diff --limit ubuntu_01
```

Khi tệp chưa có, task dự kiến báo `changed` và diff cho biết nội dung sẽ tạo. **Trong lượt check của playbook này, tệp đích chưa được ghi.**

`--check` là mô phỏng theo khả năng của module, không phải môi trường cách ly hay bảo đảm mọi playbook đều không ghi. Task có `check_mode: false` có thể vẫn chạy thật; module không hỗ trợ check có thể bị bỏ qua. `--diff` có thể lộ nội dung nhạy cảm trong đầu ra. Bài này chỉ dùng văn bản lab không có bí mật. Nguồn: [check mode và diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html).

### Bước 3: Áp dụng thật trên máy thử nghiệm

Sau khi kiểm tra diff đúng yêu cầu:

```bash
ansible-playbook -i inventory.ini site.yml --limit ubuntu_01
```

Với tệp chưa tồn tại và điều kiện lab đúng, máy này có một task thu thập facts và một task tạo tệp; recap thường là `ok=2 changed=1 unreachable=0 failed=0`.

### Bước 4: Mở rộng tới cả hai máy

```bash
ansible-playbook -i inventory.ini site.yml
```

Kỳ vọng `ubuntu_01` không đổi vì đã đúng, còn `ubuntu_02` tạo tệp. Đây là cùng một playbook, chỉ thay đổi phạm vi chạy. Nếu một máy lỗi, không kết luận rằng thay đổi trên máy còn lại đã được hoàn tác.

### Bước 5: Chạy lại và đối chiếu

Chạy lại lệnh ở bước 4. Khi không có thay đổi bên ngoài, recap rút gọn dự kiến:

```text
ubuntu_01 : ok=2 changed=0 unreachable=0 failed=0
ubuntu_02 : ok=2 changed=0 unreachable=0 failed=0
```

Đây là kết quả **dự kiến để tự đối chiếu**, không phải nhật ký đã chạy sẵn. `changed` là số task báo có thay đổi, không phải số dòng hoặc số tệp đã sửa.

Kiểm tra trực tiếp kết quả trên máy thứ nhất:

```bash
ssh ops@192.168.56.21 'stat -c "%a %U %n" "$HOME/ansible-ops007.txt"; cat "$HOME/ansible-ops007.txt"'
```

Lặp lại với máy `192.168.56.22`. Mỗi máy cần có quyền `600`, chủ tệp `ops`, đúng đường dẫn home và nội dung:

```text
Managed by Ansible - Linux operations lab 007.
```

Kết hợp kiểm tra trạng thái tệp với lần chạy lại không đổi sẽ có ý nghĩa hơn chỉ nhìn màu xanh của đầu ra.

## 6. Đọc kết quả và chẩn đoán có thứ tự

| Dấu hiệu | Ý nghĩa hoặc hướng kiểm tra |
|---|---|
| `ok` | Task thành công; không nhất thiết có thay đổi |
| `changed` | Task báo đã thay đổi, hoặc dự đoán thay đổi trong check mode |
| `UNREACHABLE` | Kiểm tra IP, đường mạng lab, SSH, user, key và host key |
| `FAILED` | Đọc lỗi task; có thể do Python, tham số, đường dẫn hoặc quyền |
| Không có máy khớp | Kiểm tra `-i`, tên nhóm, alias và `--limit` |
| Lỗi YAML | Kiểm tra thụt dòng bằng dấu cách, dấu `:` và dấu nháy |
| Lần nào cũng `changed` | So sánh nội dung, quyền và tác nhân khác đang sửa tệp |

Trình tự chẩn đoán cho lab:

1. SSH trực tiếp có hoạt động không?
2. Inventory có đúng hai máy không?
3. Module `ping` có chạy được Python không?
4. Playbook có đúng đường dẫn home và quyền người dùng không?
5. Tệp thực tế có đúng nội dung và mode không?

Dừng mở rộng khi máy thử nghiệm chưa đạt. Không dùng `ignore_errors` để che lỗi chỉ nhằm có một recap nhìn “thành công”. Khi cần tăng chi tiết đầu ra, nhớ rà soát thông tin nhạy cảm trước khi chia sẻ log.

## 7. Từ lab tới vận hành thật

Trước khi tự động hóa thay đổi quan trọng, cần:

- Tách môi trường và nhóm máy; luôn xem lại tập máy đích.
- Lưu playbook và thay đổi inventory trong quản lý phiên bản, nhưng không lưu private key hoặc mật khẩu rõ.
- Chọn module quản lý trạng thái thay cho lệnh shell khi có module phù hợp.
- Thử trên một máy, xác minh kết quả rồi mới mở rộng; có kế hoạch phục hồi riêng.
- Ghi nhận phiên bản Ansible, Python và Ubuntu đã thử nghiệm.
- Coi thay đổi Netplan, SSH, firewall, nhân Linux và nâng cấp LTS là công việc riêng có đánh giá rủi ro, không chỉ là thêm vài task vào bài nhập môn.

Ansible không tự tạo một giao dịch hoàn tác đồng loạt. Một lượt chạy có thể hoàn thành trên máy này và thất bại trên máy khác. Tính lặp an toàn giúp chạy lại sau khi sửa nguyên nhân, nhưng không thay thế backup và quy trình kiểm tra.

## Tự kiểm tra

1. Vì sao chỉ cài Ansible trên máy điều khiển vẫn có thể quản lý hai máy Ubuntu?
2. `ansible_user` khác `become` ở điểm nào?
3. Vì sao ICMP ping thành công chưa đủ để xác nhận Ansible hoạt động?
4. Trong lab, tại sao lần chạy thật thứ hai trên cùng tập máy nên có `changed=0`?
5. Nếu `--check` báo sắp tạo tệp, bạn có nên kỳ vọng tệp đã tồn tại ngay sau lượt check không?

**Đối chiếu ngắn:** Ansible dùng SSH và Python trên máy đích; user kết nối không đồng nghĩa quyền nâng cao; module ping còn kiểm tra chạy Python; nội dung và quyền tệp đã đúng thì không cần sửa; check mode của playbook lab chỉ dự đoán, chưa tạo tệp.

Điểm cốt lõi: **xác định đúng máy, mô tả đúng trạng thái, thử trong phạm vi nhỏ và xác minh sau khi chạy**.
