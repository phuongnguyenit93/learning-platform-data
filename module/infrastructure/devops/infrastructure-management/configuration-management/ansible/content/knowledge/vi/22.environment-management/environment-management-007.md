# Phát hiện sai lệch giữa cấu hình được khai báo và trạng thái thực

Trong quản lý môi trường bằng Ansible, một playbook, role hoặc collection thể hiện **trạng thái mong muốn** (*desired state*): gói phần mềm nào phải tồn tại, dịch vụ nào phải chạy, tệp cấu hình cần có nội dung và quyền gì, và thiết lập nào thay đổi theo từng môi trường. Trong khi đó, máy chủ có **trạng thái thực tế** (*observed/actual state*) có thể thay đổi vì thao tác thủ công, bản cập nhật, tiến trình khác hoặc triển khai chưa hoàn tất.

**Sai lệch cấu hình (*configuration drift*)** xuất hiện khi một thành phần đang được quản lý có trạng thái thực tế không phù hợp với cấu hình mong muốn đã được phê duyệt. Ansible giúp phát hiện sự khác biệt bằng những module khai báo trạng thái, chế độ chạy thử `--check`, hiển thị khác biệt `--diff` và các tác vụ kiểm tra chỉ đọc. Khi phù hợp, cùng playbook có thể được chạy thật để đưa máy về trạng thái đã khai báo.

Bài thuộc chương **Quản lý môi trường** của lộ trình tự động hóa hạ tầng bằng Ansible. Trọng tâm là cách **phát hiện, diễn giải, xác nhận và xử lý sai lệch** giữa nhiều host hoặc môi trường staging/production một cách có kiểm soát.

## 1. Hiểu đúng ba trạng thái trong một lần kiểm tra

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Trạng thái mong muốn** | Repository, inventory và biến Ansible yêu cầu máy như thế nào? | `/etc/motd` phải chứa thông báo vận hành thống nhất, owner là `root`, mode `0644`. |
| **Trạng thái thực tế** | Máy đích đang có giá trị nào? | `/etc/motd` bị sửa thành một thông báo thủ công, mode đổi thành `0666`. |
| **Sai lệch** | Có điểm nào của máy đích khác điều được khai báo hay không? | Nội dung hoặc quyền file khác với khai báo trong task `ansible.builtin.copy`. |

Có thể mô tả đơn giản:

```text
Desired state (Git + role/playbook + vars + inventory)
                       |
                       v
             Ansible đối chiếu host
                       |
                       v
           Actual state trên máy đích
                       |
           [khác nhau ở phần quản lý]
                       |
                       v
           Drift / cần hội tụ trạng thái
```

Điều quan trọng là **Ansible chỉ đánh giá những thành phần được task quản lý**. Một playbook chỉ cấu hình `/etc/motd` không thể kết luận toàn bộ hệ điều hành không có drift về firewall, dịch vụ, phiên bản package hoặc tài khoản người dùng.

Ngoài ra, `changed=1` trong một lượt `--check` chỉ có nghĩa module **dự báo cần thay đổi** để đưa thành phần về cấu hình đang khai báo; nó **chưa chứng minh nguyên nhân** là ai đó sửa máy ngoài quy trình. Nếu Git vừa thay đổi giá trị mong muốn nhưng chưa triển khai, sự khác biệt có thể là một **thay đổi đã lên kế hoạch**, không phải drift ngoài ý muốn. Muốn phân loại đúng, phải đối chiếu thêm phiên bản cấu hình đã được triển khai và nhật ký thay đổi.

### Những nguyên nhân thường gặp

- Người vận hành sửa trực tiếp tệp cấu hình trên một máy rồi quên cập nhật Git.
- Công cụ khác cùng sửa file, service hoặc package mà Ansible đang quản lý.
- Một host bị bỏ qua ở lần triển khai trước do mất kết nối, `--limit`, tag hoặc điều kiện `when`.
- Inventory, `group_vars`, `host_vars` hoặc biến ưu tiên cao thay đổi, khiến hai máy tưởng cùng nhóm lại nhận cấu hình khác nhau.
- Bản vá hệ điều hành hay gói mới làm thay đổi trạng thái so với phiên bản kỳ vọng.
- Tác vụ dùng lệnh không có tính idempotent, template chứa dữ liệu thay đổi mỗi lần chạy hoặc cấu hình sinh ngẫu nhiên.
- Role/collection được cập nhật nhưng chưa được khóa phiên bản và kiểm thử lại.

## 2. Ansible phát hiện sai lệch như thế nào?

Ansible có nhiều module theo mô hình **khai báo trạng thái**. Thay vì viết lệnh “sửa tệp” không điều kiện, một task cho biết tệp cần có nội dung và thuộc tính gì. Module kiểm tra trạng thái thực, so sánh với khai báo rồi báo `ok` hoặc `changed`; trong chế độ thông thường, module cũng thực hiện thay đổi khi cần.

Ví dụ:

```yaml
- name: Bảo đảm file thông báo thống nhất
  ansible.builtin.copy:
    dest: /etc/motd
    content: |
      Managed by Ansible
      Contact: operations@example.invalid
    owner: root
    group: root
    mode: "0644"
  become: true
```

Nếu file đang có đúng nội dung và metadata, task thường trả `ok`. Nếu khác, task thông thường ghi lại tệp và trả `changed`. Với `--check`, module `copy` dự đoán sự thay đổi **mà không ghi đè file**. Với `--diff`, Ansible có thể hiển thị phần nội dung trước và sau do module hỗ trợ.

Không phải mọi module đều hỗ trợ đầy đủ `check_mode` và `diff_mode`. Tác vụ `command`/`shell` hoặc module bên thứ ba có thể cần điều kiện riêng, bị bỏ qua trong check mode hoặc báo kết quả không đủ tin cậy. Vì vậy, **không xem recap `changed=0` là chứng nhận toàn bộ hệ thống không có drift** khi có task bị skip, host không kết nối được hoặc trạng thái không được quản lý.

## 3. Ví dụ thực hành: phát hiện drift của tệp cấu hình trên staging

Bài thực hành dùng một máy **Ubuntu/Debian thử nghiệm** có SSH, Python, quyền `sudo` và tệp `/etc/motd`; máy điều khiển đã cài Ansible. Mục tiêu là giữ thông báo vận hành nhất quán theo môi trường. Không dùng bí mật trong ví dụ, nên có thể kiểm tra nội dung bằng `--diff`.

### Bước 1. Cấu trúc dự án

```text
ansible-project/
├── baseline.yml
└── inventories/
    ├── staging/
    │   ├── hosts.yml
    │   └── group_vars/
    │       └── managed_linux.yml
    └── production/
        ├── hosts.yml
        └── group_vars/
            └── managed_linux.yml
```

**`inventories/staging/hosts.yml`**:

```yaml
---
all:
  children:
    managed_linux:
      hosts:
        app-stg-01.example.internal:
          ansible_user: automation
```

**`inventories/staging/group_vars/managed_linux.yml`**:

```yaml
---
deployment_environment: staging
operations_contact: ops-staging@example.invalid
```

**`inventories/production/hosts.yml`**:

```yaml
---
all:
  children:
    managed_linux:
      hosts:
        app-prod-01.example.internal:
          ansible_user: automation
```

**`inventories/production/group_vars/managed_linux.yml`**:

```yaml
---
deployment_environment: production
operations_contact: ops@example.invalid
```

Địa chỉ host và email dùng tên miền minh họa, phải thay bằng môi trường thực sự do bạn quản trị. Hai inventory dùng **cùng một playbook** nhưng thay dữ liệu theo môi trường. Các file `group_vars/managed_linux.yml` được Ansible nạp theo inventory khi nhóm `managed_linux` có mặt.

### Bước 2. Khai báo trạng thái mong muốn trong playbook

**`baseline.yml`**:

```yaml
---
- name: Bảo đảm cấu hình thông báo vận hành
  hosts: managed_linux
  become: true
  gather_facts: false

  tasks:
    - name: Bảo đảm nội dung và quyền của /etc/motd
      ansible.builtin.copy:
        dest: /etc/motd
        content: |
          Managed by Ansible
          Environment: {{ deployment_environment }}
          Contact: {{ operations_contact }}
        owner: root
        group: root
        mode: "0644"
      register: motd_result

    - name: Hiển thị kết quả đối chiếu MOTD
      ansible.builtin.debug:
        msg: "MOTD cần thay đổi hoặc đã thay đổi: {{ motd_result.changed | bool }}"
```

Playbook nêu rõ cả **nội dung, chủ sở hữu, nhóm và mode**. Ansible sẽ đánh giá toàn bộ các thuộc tính đó trên mỗi máy trong nhóm `managed_linux`. `register` ghi lại kết quả task; `debug` chỉ in boolean `changed`, không chứa bí mật.

Trong chế độ `--check`, câu “cần thay đổi” là dự báo. Trong lượt chạy thật, cùng biến `changed` nghĩa là task **đã thực hiện thay đổi**. Cần đọc kết quả trong đúng ngữ cảnh để tránh hiểu nhầm.

### Bước 3. Kiểm tra cú pháp, phạm vi và kết nối

Từ thư mục `ansible-project/`:

```bash
# Xem các host Ansible sẽ nhận diện
ansible-inventory \
  -i inventories/staging/hosts.yml \
  --graph

# Xác nhận cú pháp playbook
ansible-playbook \
  -i inventories/staging/hosts.yml \
  baseline.yml --syntax-check

# Xác nhận phạm vi tác động thực tế
ansible-playbook \
  -i inventories/staging/hosts.yml \
  baseline.yml --list-hosts

# Kiểm tra kết nối tới đúng host
ansible \
  -i inventories/staging/hosts.yml \
  managed_linux -m ansible.builtin.ping
```

`ansible.builtin.ping` kiểm tra kết nối Ansible và khả năng chạy Python trên máy đích, không phải ICMP ping. Khi lần kiểm tra kết nối thất bại, không được kết luận host đó “không có drift”; đơn giản là **chưa có dữ liệu quan sát được**.

### Bước 4. Chạy kiểm tra drift mà không sửa host

```bash
ansible-playbook \
  -i inventories/staging/hosts.yml \
  baseline.yml \
  --check --diff \
  --limit app-stg-01.example.internal
```

Ý nghĩa các cờ:

| Cờ | Mục đích | Giới hạn |
| --- | --- | --- |
| `--check` (`-C`) | Yêu cầu các module hỗ trợ **dự đoán** thay đổi nhưng không áp dụng. | Một số module không hỗ trợ hoặc mô phỏng chưa đủ. |
| `--diff` (`-D`) | In thay đổi nội dung/thuộc tính khi module hỗ trợ. | Có thể làm lộ bí mật, không phù hợp với mọi tệp. |
| `--limit` | Giới hạn host được chạy để kiểm tra an toàn trên phạm vi nhỏ. | Không tự kiểm tra quyền truy cập và không chứng minh toàn bộ host đã được kiểm tra. |
| `--syntax-check` | Kiểm tra cú pháp và cấu trúc playbook. | Không chứng minh trạng thái thực tế đúng. |
| `--list-hosts` | Hiển thị đối tượng dự kiến bị ảnh hưởng. | Không truy cập để quan sát cấu hình các máy đích. |

Khi file `/etc/motd` đã khớp, task `copy` thường trả `ok` và `motd_result.changed` là `false`. Nếu file khác, Ansible dự báo `changed` và với `--diff` có thể hiển thị đoạn trước/sau. **Không có thay đổi được áp dụng lên host trong chế độ check** đối với task `copy` này.

### Bước 5. Tạo drift có chủ đích trên máy lab

Trong **máy thử nghiệm được phép sử dụng**, một quản trị viên có thể thay nội dung MOTD nhằm minh họa một thay đổi ngoài repository:

```bash
# Chỉ thực hiện trên máy LAB, không chạy trong production
sudo cp /etc/motd /tmp/motd.lab.backup
printf 'Modified manually on lab host\n' | sudo tee /etc/motd
```

Đây là lệnh **chạy trên host lab**, không phải máy điều khiển Ansible. Lệnh này làm thay đổi file được quản lý; chạy lại lệnh `ansible-playbook ... --check --diff` từ **control node** để quan sát.

Ví dụ rút gọn về kết quả dự kiến (chỉ minh họa, không phải output đã chạy):

```text
TASK [Bảo đảm nội dung và quyền của /etc/motd]
--- before: /etc/motd
+++ after: /etc/motd
@@
-Modified manually on lab host
+Managed by Ansible
+Environment: staging
+Contact: ops-staging@example.invalid
changed: [app-stg-01.example.internal]

PLAY RECAP
app-stg-01.example.internal : ok=2 changed=1 unreachable=0 failed=0
```

Trong trường hợp này, tệp đã bị sửa thủ công nên sự khác biệt là **drift thực sự**. Nếu nhóm vận hành vừa thay nội dung trong Git nhưng chưa triển khai, kết quả `changed=1` cũng có thể xuất hiện dù không ai can thiệp máy: đó là **thay đổi cấu hình đang chờ áp dụng**. Chỉ dựa vào một dòng recap thì không phân biệt được hai trường hợp.

### Bước 6. Khắc phục có kiểm soát và kiểm tra lại

Sau khi xác nhận commit cấu hình mong muốn, phạm vi host và có phê duyệt vận hành phù hợp:

```bash
# Chạy thật: hội tụ trạng thái của một host staging
ansible-playbook \
  -i inventories/staging/hosts.yml \
  baseline.yml \
  --limit app-stg-01.example.internal

# Dự báo lại: kỳ vọng changed=0 nếu trạng thái đã hội tụ
ansible-playbook \
  -i inventories/staging/hosts.yml \
  baseline.yml \
  --check --diff \
  --limit app-stg-01.example.internal
```

Nếu task `copy` đã đưa MOTD về đúng trạng thái, lượt kiểm tra thứ hai thường báo `changed=0`. Đó là minh họa tính **idempotent**: chạy cùng cấu hình lên máy đã đúng trạng thái sẽ không làm thay đổi lại những phần được quản lý. Khi kiểm thử hoàn tất trên staging, mới đánh giá phạm vi rollout ở production.

Bản sao lưu `/tmp/motd.lab.backup` chỉ dùng trong bài lab. Không xem việc sao chép này là hệ thống backup hay rollback production; nếu cần khôi phục thay đổi trong môi trường thật, phải dùng quy trình backup và phục hồi được tổ chức phê duyệt.

## 4. Phân biệt drift với thay đổi có chủ đích

Quan sát Ansible trả `changed` có ít nhất bốn cách diễn giải:

| Kết quả | Cách hiểu có thể có | Bước xác minh |
| --- | --- | --- |
| Git được phê duyệt không đổi, nhưng file trên host thay đổi ngoài quy trình. | **Drift do thay đổi ngoài ý muốn**. | So sánh với commit đã triển khai; xem lịch sử quản trị máy. |
| Commit mới sửa template hoặc biến nhưng chưa rollout. | **Thay đổi mong muốn đang chờ triển khai**. | Đọc pull request, release và lịch triển khai. |
| Mỗi lần check đều dự báo changed mặc dù chưa có ai sửa máy. | **False positive hoặc tác vụ không ổn định**. | Kiểm tra dữ liệu động, module không hỗ trợ check, template có timestamp ngẫu nhiên. |
| Task bị skip hoặc host unreachable, recap vẫn không báo changed cho task đó. | **Thiếu dữ liệu quan sát**. | Kiểm tra kết nối, `when`, tags, quyền và module hỗ trợ. |

Quy trình phân loại nên dựa trên **cùng một snapshot cấu hình**: phiên bản Git, phiên bản role/collection, inventory đang dùng, biến có hiệu lực và môi trường đích. Nếu người kiểm tra dùng một revision mới còn máy đã triển khai revision cũ, kiểm tra sẽ cho thấy chênh lệch nhưng chưa thể kết luận sự cố.

### Vì sao phiên bản gói phần mềm có thể gây hiểu nhầm?

Ví dụ task:

```yaml
- name: Bảo đảm Nginx đã được cài
  ansible.builtin.apt:
    name: nginx
    state: present
  become: true
```

Task này chỉ yêu cầu **gói `nginx` tồn tại**, không bắt buộc một phiên bản cụ thể. Nếu máy A và B có những bản Nginx khác nhau nhưng cả hai đều được cài, kiểm tra `state: present` có thể không nhận diện đó là sai lệch vì **khai báo chưa yêu cầu đồng nhất version**.

Nếu chính sách đòi bản cụ thể, cần xác định chính xác bản đó trong kho gói của từng hệ điều hành và mã hóa chính sách vào cấu hình hoặc kiểm tra riêng. Không tự động nâng cấp/hạ cấp package trên production chỉ để hai máy có số phiên bản giống nhau; hãy đánh giá khả năng tương thích, bảo mật và cửa sổ bảo trì.

## 5. Phát hiện drift bằng kiểm tra chỉ đọc

`--check` phù hợp khi module quản lý trạng thái hỗ trợ mô phỏng. Khi cần **audit một thuộc tính đặc biệt** mà playbook không có module quản lý trực tiếp, có thể dùng module chỉ đọc kết hợp `assert`.

Ví dụ: phát hiện file `/etc/motd` thiếu hoặc có mode không đúng, **không chỉnh sửa file**.

```yaml
---
- name: Audit thuộc tính file MOTD
  hosts: managed_linux
  gather_facts: false
  become: true

  tasks:
    - name: Đọc thông tin file
      ansible.builtin.stat:
        path: /etc/motd
      register: motd_stat

    - name: Xác nhận file và quyền mong muốn
      ansible.builtin.assert:
        that:
          - motd_stat.stat.exists
          - motd_stat.stat.isreg
          - motd_stat.stat.mode == "0644"
        fail_msg: "MOTD thiếu, không phải file thường hoặc sai mode"
        success_msg: "MOTD tồn tại và có mode 0644"
```

Có thể lưu đoạn này thành `audit-motd.yml` trong dự án mẫu rồi chạy:

```bash
ansible-playbook \
  -i inventories/staging/hosts.yml \
  audit-motd.yml \
  --limit app-stg-01.example.internal
```

`stat` đọc metadata của file; `assert` kiểm tra điều kiện. Tác vụ không triển khai cấu hình. Tuy nhiên, kiểm tra này **chưa đối chiếu nội dung**: file có mode đúng nhưng bị sửa câu chữ vẫn có thể vượt qua. Nếu cần xác minh nội dung, dùng so sánh checksum/nội dung trong một quy trình được thiết kế rõ, hoặc dùng task quản lý bằng `copy`/`template` với check mode như ví dụ chính.

Cần thận trọng nếu dùng `stat.checksum`: checksum chỉ so sánh được với giá trị tham chiếu của **đúng nội dung và thuật toán**, còn dữ liệu sinh từ template Jinja2 có thể khác theo biến môi trường. Tự tính checksum từ chuỗi thiếu newline hoặc sai encoding dễ gây báo drift giả.

## 6. Mở rộng thành quy trình kiểm tra nhiều máy, nhiều môi trường

Khi có hàng chục hay hàng trăm host, cần kiểm tra đều đặn nhưng vẫn giữ dấu vết cấu hình và giới hạn ảnh hưởng.

```mermaid
flowchart TD
    A["Phiên bản Git đã phê duyệt<br/>Playbook + roles + vars"] --> B["Chọn inventory và giới hạn host"]
    B --> C["syntax-check / list-hosts / kiểm tra kết nối"]
    C --> D["Chạy check mode trên các host đủ điều kiện"]
    D --> E{"Có thay đổi dự báo,<br/>lỗi hoặc host không kết nối?"}
    E -->|Không| F["Ghi nhận đạt trên phần được quản lý"]
    E -->|Có| G["Đối chiếu commit triển khai / change ticket"]
    G --> H{"Drift ngoài ý muốn?"}
    H -->|Có| I["Điều tra nguyên nhân, review bản sửa"]
    H -->|Không| J["Thay đổi đã lên kế hoạch / cần cải thiện audit"]
    I --> K["Áp dụng có kiểm soát, kiểm tra lại"]
    J --> K
```

Một quy trình vận hành khả thi:

1. **Xác định cấu hình chuẩn.** Ghi Git revision, phiên bản Ansible và collection/role, inventory, tham số đầu vào. Không trộn cấu hình chưa phê duyệt với baseline đã triển khai.
2. **Xác nhận nhóm host.** Dùng `ansible-inventory --graph` và `--list-hosts`, tránh áp dụng nhầm production khi muốn kiểm tra staging.
3. **Đánh giá khả năng kiểm tra.** Rà các task có `check_mode: false`, `shell`, module bên thứ ba, tasks cần state từ lần chạy trước; bổ sung audit chỉ đọc ở nơi cần.
4. **Chạy dự báo thay đổi.** Với dữ liệu công khai, dùng `--check --diff` trên staging hoặc một số host. Với secret, dùng `--check` và che thông tin nhạy cảm, **không xuất diff bí mật**.
5. **Phân loại kết quả.** Ghi host `changed`, `failed`, `unreachable`, task bị skip và diff có ý nghĩa; liên kết với thay đổi đã phê duyệt.
6. **Xử lý nguyên nhân.** Nếu cấu hình chuẩn sai, sửa Git qua review; nếu máy bị sửa ngoài luồng, khắc phục nguyên nhân và hội tụ lại theo chuẩn. Tránh sửa thủ công trên nhiều host rồi mới tìm cách đồng bộ.
7. **Chạy lại để xác minh.** Sau rollout, kiểm tra idempotency và xác nhận phạm vi host đã đạt trạng thái mong muốn ở những thuộc tính được quản lý.

### Khi dùng CI/CD để phát hiện drift

Một job định kỳ hoặc trước triển khai có thể chạy `--check` với cùng inventory và Git revision được kiểm soát. Job cần tài khoản máy đích có đủ quyền **quan sát**, cấu hình `become` khi cần và cách cung cấp bí mật an toàn (ví dụ Ansible Vault kết hợp secret manager). Hãy lưu báo cáo kết quả đủ để kiểm toán nhưng tránh in thông tin bí mật.

Đừng thiết kế luật giám sát chỉ dựa vào **exit code bằng 0**: `ansible-playbook --check` thường có thể kết thúc thành công **dù dự báo `changed > 0`**. Job muốn báo động drift phải đọc kết quả tác vụ/recap bằng định dạng có cấu trúc hoặc một bước đánh giá rõ ràng, đồng thời coi `unreachable` và `failed` là trạng thái chưa đạt kiểm tra. Hạn chế phân tích regex trên log văn bản vì định dạng callback và nhiều kết quả có thể thay đổi.

Đồng thời, `changed > 0` không tự chứng minh drift ngoài ý muốn; pipeline cần có baseline đã triển khai và quy tắc phân loại thay đổi theo lịch rollout.

## 7. Vai trò của inventory, biến, roles, collections và Vault

Phát hiện drift không chỉ là đối chiếu file. Từ kiến trúc Ansible, các nguồn sau ảnh hưởng trực tiếp đến **trạng thái mong muốn mà module thực sự nhận**:

| Nguồn | Rủi ro sai lệch | Biện pháp |
| --- | --- | --- |
| **Inventory** | Nhầm nhóm, host mới chưa được quản lý hoặc host bị `--limit` loại khỏi lần kiểm tra. | Xem danh sách host, thay đổi inventory qua review, kiểm tra độ phủ. |
| **Biến và Jinja2** | Biến môi trường, extra vars hoặc template sinh nội dung không ổn định. | Cố định giá trị mong muốn, đặt tên biến rõ, tránh timestamp/ngẫu nhiên không cần thiết. |
| **Role** | Chỉ một phần role chạy do tags/`when`, hoặc role bị thay đổi qua phiên bản. | Chốt version, rà các task/handler và tác vụ hỗ trợ check mode. |
| **Collection** | Plugin/module thay đổi hành vi giữa các phiên bản. | Khóa dependencies bằng `requirements.yml`, thử nghiệm trước nâng cấp. |
| **Ansible Vault** | Thiếu mật khẩu làm task lỗi, hoặc `--diff`/log làm lộ secret sau giải mã. | Cấp bí mật đúng phạm vi, dùng `no_log` và hạn chế diff với dữ liệu nhạy cảm. |
| **Kết nối và đặc quyền** | Host unreachable hoặc thiếu `become` nên không đọc được trạng thái thật. | Xác nhận SSH, Python, quyền cần thiết; báo rõ host chưa kiểm tra. |

Một điểm quan trọng với biến: cấu hình chuẩn không chỉ nằm trong file `baseline.yml`. Giá trị cuối cùng có thể đến từ `group_vars`, `host_vars`, role defaults/vars, biến play và `--extra-vars` với độ ưu tiên khác nhau. Nếu pipeline kiểm tra bằng `--extra-vars` khác với lần triển khai, báo cáo drift có thể đánh giá một **mục tiêu cấu hình khác**. Luôn lưu dấu vết tham số đầu vào và không để secret xuất hiện trong báo cáo.

## 8. Các giới hạn và sai lầm cần tránh

### Không đồng nhất `changed=0` với “máy hoàn toàn tuân thủ”

Kết quả `changed=0` có thể là tín hiệu tốt **đối với các task đã chạy và quan sát được**. Tuy nhiên:

- Một task dùng `when: false` bị bỏ qua và không kiểm tra cấu hình nào.
- Một module không hỗ trợ check mode có thể bị skip.
- Một playbook không quản lý firewall hoặc tài khoản nên không thể khẳng định chúng đúng.
- Một host unreachable không có kết quả trạng thái.
- Một task chỉ yêu cầu package `present` không kiểm tra exact version.
- Tác vụ dùng `command` tự định nghĩa `changed_when: false` có thể che thay đổi, nếu không có cơ chế audit khác.

Để có mức độ tin cậy cao hơn, xây dựng danh mục các **thuộc tính cần quản lý**, theo dõi tỷ lệ được kiểm tra và kiểm tra bổ sung bằng `stat`, `assert`, `package_facts`, `service_facts` hoặc công cụ giám sát cấu hình khi thích hợp. Các module đọc facts quan sát trạng thái, nhưng bản thân chúng không biến một thuộc tính thành chính sách; phải có so sánh với baseline.

### Không dùng check mode như bằng chứng thay thế chạy thử

Một tác vụ cài package với `--check` có thể dự báo cài thành công, nhưng các task cấu hình service tiếp theo có thể không chạy được vì package chưa thực sự có mặt. Một số module xử lý API từ xa, thao tác shell, thay đổi phụ thuộc dữ liệu runtime hoặc handler có hành vi khác giữa check mode và chạy thật. Dùng máy staging có trạng thái tương đối giống production để thử, rồi triển khai theo lô.

### Không dùng diff cho secret

`--diff` có thể in nội dung tệp hoặc biến trước/sau. Nếu đang quản lý chứng chỉ, private key, token hoặc password trong template, phải đánh giá đầu ra và đặt `no_log: true` ở task phù hợp; chỉ xuất báo cáo trạng thái đã được che thông tin. **Ansible Vault mã hóa dữ liệu khi lưu trữ, nhưng không bảo đảm dữ liệu đã giải mã không xuất hiện trong log**.

### Không tự động sửa mọi drift trước khi điều tra

Một sai lệch có thể phản ánh thay đổi khẩn cấp để phục hồi dịch vụ, cấu hình chuẩn đã lỗi thời, hoặc một công cụ thứ hai đang sở hữu tài nguyên. Việc cứ chạy playbook lặp lại có thể gây gián đoạn hoặc giằng co giữa các công cụ. Khi phát hiện drift trên production, nên xác nhận nguyên nhân và quyền sở hữu cấu hình trước khi quyết định khôi phục về chuẩn hay cập nhật cấu hình mong muốn.

## 9. Checklist nghiệm thu năng lực phát hiện drift

- [ ] Mỗi thuộc tính quan trọng có **trạng thái mong muốn** được mô tả rõ trong playbook, role hoặc chính sách bổ sung.
- [ ] Inventory, biến, role/collection version và Git revision của lần kiểm tra được xác định.
- [ ] Có lệnh xác minh `--syntax-check`, `--list-hosts`, kết nối và quyền truy cập host.
- [ ] Đã rà soát module nào hỗ trợ `--check`/`--diff`, task nào bị skip hoặc cần audit riêng.
- [ ] Với tệp không nhạy cảm, kết quả dự báo thể hiện được nội dung hoặc thuộc tính khác biệt.
- [ ] Với bí mật, báo cáo chỉ chứa thông tin cần thiết, không lộ bản rõ từ Vault/template.
- [ ] Kết quả phân biệt **planned change**, **drift ngoài ý muốn**, **false positive** và **host chưa quan sát được**.
- [ ] Có bước xử lý drift qua thay đổi được review, thử trên staging và áp dụng theo phạm vi host.
- [ ] Chạy lại cùng trạng thái mong muốn để xác nhận idempotency trên phần tài nguyên được quản lý.
- [ ] Có lịch kiểm tra định kỳ và đầu mối chịu trách nhiệm điều tra cảnh báo trên production.

Phát hiện sai lệch hiệu quả là sự kết hợp giữa **khai báo trạng thái rõ ràng**, **quan sát máy đúng phạm vi**, **đối chiếu với phiên bản cấu hình đã phê duyệt** và **xử lý thay đổi có kiểm soát**. Khi thực hiện nhất quán, Ansible giúp giảm khác biệt cấu hình giữa các máy và hạn chế tình trạng môi trường chỉ chạy đúng nhờ những chỉnh sửa thủ công không được ghi nhận.

### Tài liệu tham khảo

- [Ansible — Validating tasks: check mode và diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — ansible-playbook CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
- [Ansible — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html)
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — Managing sensitive data with Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
