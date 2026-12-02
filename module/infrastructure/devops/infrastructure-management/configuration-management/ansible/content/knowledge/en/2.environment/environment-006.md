# Thiết lập `ansible.cfg` theo phạm vi dự án

Khi mới học Ansible, bạn có thể chạy `ansible` hoặc `ansible-playbook` bằng cách truyền đầy đủ đường dẫn inventory, số kết nối song song và nhiều tùy chọn khác trên dòng lệnh. Nhưng khi dự án lớn dần, các lệnh thủ công dễ không đồng nhất: một thành viên dùng inventory thử nghiệm, người khác dùng inventory hệ thống, còn pipeline CI chạy từ thư mục khác nên nạp cấu hình không như mong đợi.

**`ansible.cfg` là tệp cấu hình của Ansible trên máy điều khiển** (*control node*). Đặt một tệp cấu hình phù hợp ngay trong thư mục dự án giúp nhóm thống nhất các giá trị mặc định như inventory, đường dẫn roles/collections, số tiến trình song song và hành vi kiểm tra SSH. Mục đích không phải gom mọi thiết lập vào một file, mà là cung cấp **điểm xuất phát dễ tái lập**, sau đó dùng inventory, biến, playbook và tùy chọn dòng lệnh để thể hiện khác biệt cần thiết giữa môi trường.

Bài học thuộc phần **Môi trường** của Ansible: bạn sẽ biết Ansible tìm `ansible.cfg` ở đâu, cách thiết lập tệp theo phạm vi dự án, cách kiểm tra cấu hình thực sự đang có hiệu lực và cách vận hành an toàn khi có nhiều inventory, nhiều máy và nhiều người cùng làm việc.

## 1. Phân biệt phạm vi và vai trò của `ansible.cfg`

Ansible có nhiều nguồn dữ liệu phục vụ các mục đích khác nhau:

| Thành phần | Quản lý điều gì? | Ví dụ |
| --- | --- | --- |
| `ansible.cfg` | Giá trị mặc định cho **công cụ Ansible trên control node** | `inventory`, `roles_path`, `forks`, `host_key_checking` |
| Inventory và `group_vars` / `host_vars` | Máy được quản lý, nhóm máy và biến theo từng host/nhóm | `ansible_host`, `ansible_user`, `ansible_port` |
| Playbook / role | Công việc cấu hình cần thực thi | Cài Nginx, render template Jinja2, khởi động dịch vụ |
| Collections | Nội dung mở rộng: module, plugin, role và playbook đóng gói | `community.general`, `ansible.posix` |
| Ansible Vault | Mã hóa dữ liệu nhạy cảm lưu trong file | Mật khẩu hoặc token trong tệp biến đã mã hóa |

Ví dụ, `forks = 10` là giá trị mặc định về mức song song cho các lần chạy trong dự án. Trong khi đó, máy nào cần dùng tài khoản `deploy` nên được khai báo ở inventory/group vars khi nó khác nhau theo môi trường. Nội dung cấu hình ứng dụng thuộc về template hoặc biến Jinja2, không nên đặt lẫn vào `ansible.cfg`.

**Phạm vi dự án** ở đây có nghĩa là cách tổ chức tệp, thư mục làm việc và biến môi trường để mỗi lần gọi Ansible từ dự án sẽ nạp đúng cấu hình. Ansible không có cơ chế tự động tìm `ansible.cfg` ở mọi thư mục cha của playbook như một số công cụ khác.

## 2. Ansible tìm `ansible.cfg` theo thứ tự nào?

Ansible chọn **tệp đầu tiên tìm thấy** theo thứ tự ưu tiên sau:

1. Đường dẫn do biến môi trường `ANSIBLE_CONFIG` chỉ định, nếu được đặt.
2. `./ansible.cfg` trong **thư mục làm việc hiện tại** (*current working directory – CWD*).
3. `~/.ansible.cfg` trong thư mục home của người chạy.
4. `/etc/ansible/ansible.cfg` ở phạm vi hệ thống.

Nếu không tìm thấy tệp nào, Ansible sử dụng các giá trị mặc định tích hợp. Ansible **không gộp đồng thời** nhiều tệp `ansible.cfg`; sau khi chọn được một tệp, các tệp ở vị trí ưu tiên thấp hơn sẽ bị bỏ qua.

```text
Ví dụ đang đứng tại /home/dev/web-automation:

ANSIBLE_CONFIG được chỉ định? ── Có ──> Dùng file được chỉ định
             │ Không
             ▼
./ansible.cfg tồn tại? ─────── Có ──> Dùng file của thư mục hiện tại
             │ Không
             ▼
~/.ansible.cfg tồn tại? ────── Có ──> Dùng file của người dùng
             │ Không
             ▼
/etc/ansible/ansible.cfg? ──── Có ──> Dùng file hệ thống
             │ Không
             ▼
        Dùng mặc định tích hợp
```

**Chú ý:** việc mở playbook ở `/home/dev/web-automation/playbooks/site.yml` không khiến Ansible tự tìm `/home/dev/web-automation/ansible.cfg` nếu bạn chạy lệnh từ một thư mục khác. Đây là nguyên nhân phổ biến dẫn đến việc chạy đúng playbook nhưng dùng sai inventory hoặc sai đường dẫn collection.

Để chọn file một cách tường minh trong phiên shell:

```bash
export ANSIBLE_CONFIG=/home/dev/web-automation/ansible.cfg
ansible --version
ansible-config dump --only-changed
```

Biến `ANSIBLE_CONFIG` là **biến chọn tệp cấu hình**. Các biến như `ANSIBLE_INVENTORY`, `ANSIBLE_FORKS` hoặc `ANSIBLE_HOST_KEY_CHECKING` lại có thể **ghi đè một giá trị cụ thể** đọc từ tệp đang dùng.

### Bảo vệ thư mục làm việc

Ansible không tự động nạp `./ansible.cfg` nếu thư mục hiện tại có quyền ghi cho tất cả người dùng (*world-writable*), vì một người khác có thể cài tệp cấu hình độc hại vào đó. Cần đặt dự án trong thư mục có quyền truy cập phù hợp; đặc biệt chú ý thư mục mount từ máy host, container hoặc WSL. Chỉ định `ANSIBLE_CONFIG` có thể chọn tệp một cách tường minh, nhưng **không làm tệp cấu hình không đáng tin trở nên an toàn**.

## 3. Tạo cấu trúc dự án để quản lý cấu hình

Giả sử nhóm quản lý các máy chủ web bằng SSH. Một cấu trúc minh họa:

```text
web-automation/
├── ansible.cfg
├── inventories/
│   ├── dev/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all.yml
│   └── prod/
│       ├── hosts.yml
│       └── group_vars/
│           └── all.yml
├── playbooks/
│   └── site.yml
├── roles/
├── collections/
│   └── requirements.yml
└── README.md
```

Trong cấu trúc này:

- `ansible.cfg` nằm ở gốc dự án, nơi các thành viên thường bắt đầu chạy lệnh.
- `inventories/dev` và `inventories/prod` chứa nguồn máy và biến tương ứng; không trộn host phát triển với host sản xuất.
- `roles/` chứa những role do dự án quản lý hoặc cài đặt theo yêu cầu.
- `collections/requirements.yml` mô tả các collection cần cài; các collection đã cài có thể nằm trong `collections/ansible_collections/<namespace>/<collection>`.
- `playbooks/site.yml` là entry point chính cho các thao tác triển khai.

Đây là một cách tổ chức tham khảo. Nếu tổ chức có quy tắc layout riêng, hãy điều chỉnh để phù hợp, miễn là đường dẫn được khai báo rõ và mọi người kiểm tra được cấu hình đang có hiệu lực.

### Ví dụ inventory của môi trường phát triển

Tệp `inventories/dev/hosts.yml`:

```yaml
all:
  children:
    webservers:
      hosts:
        web01-dev.example.net:
          ansible_host: 192.0.2.10
        web02-dev.example.net:
          ansible_host: 192.0.2.11
```

Tệp `inventories/dev/group_vars/all.yml`:

```yaml
ansible_user: deploy
ansible_port: 22
```

Địa chỉ IP ở đây thuộc dải dành cho tài liệu minh họa; thay bằng địa chỉ thật của môi trường thử nghiệm khi thực hành. Để biến `group_vars` được Ansible nạp theo inventory, có thể đặt chúng cạnh nguồn inventory như ví dụ. Có những bố cục khác được Ansible hỗ trợ, nhưng việc thống nhất một bố cục sẽ dễ bảo trì hơn.

## 4. Viết tệp `ansible.cfg` của dự án

`ansible.cfg` dùng định dạng **INI**, không phải YAML. Tên section được đặt trong dấu ngoặc vuông; mỗi tùy chọn có dạng `key = value`.

Tạo tệp `web-automation/ansible.cfg` với nội dung:

```ini
[defaults]
inventory = ./inventories/dev/hosts.yml
roles_path = ./roles
collections_path = ./collections
forks = 10
timeout = 20
host_key_checking = True

[privilege_escalation]
become = False
```

Đây là cấu hình khởi đầu có chủ đích: ưu tiên inventory phát triển, giữ việc kiểm tra khóa máy chủ SSH và không mặc định nâng quyền cho mọi tác vụ. Nếu playbook cần đặc quyền, có thể khai báo `become: true` ở play/task thích hợp hoặc truyền tùy chọn tương ứng khi chạy.

### Ý nghĩa từng thiết lập

| Section / khóa | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `[defaults] inventory` | Nguồn inventory dùng mặc định nếu không chỉ định nguồn khác | Truyền `-i` khi cần chọn rõ môi trường |
| `[defaults] roles_path` | Các thư mục Ansible dùng để tìm role | Đường dẫn phải phù hợp cách tổ chức dự án |
| `[defaults] collections_path` | Đường dẫn tìm collections | Collection thường có cấu trúc `ansible_collections/<namespace>/<name>` bên trong |
| `[defaults] forks` | Giới hạn số worker process thực thi song song | Tăng vừa phải theo tài nguyên control node và tải của máy đích |
| `[defaults] timeout` | Thời gian chờ kết nối mặc định, tính bằng giây | Không phải thời gian tối đa cho toàn bộ playbook |
| `[defaults] host_key_checking` | Kiểm tra khóa định danh máy chủ SSH | Nên giữ `True` để hạn chế giả mạo máy chủ |
| `[privilege_escalation] become` | Giá trị mặc định của việc nâng quyền | Đặt `False` nếu không muốn mọi tác vụ mặc định nâng quyền |

Cấu hình này chỉ là **giá trị mặc định** cho dự án. Ví dụ, `forks = 10` không có nghĩa là lúc nào cũng có đúng mười máy đang được thao tác; số host, chiến lược thực thi, `serial` và các tác vụ đang chạy còn ảnh hưởng mức song song thực tế.

Tùy phiên bản `ansible-core`, tên khóa và giá trị hỗ trợ có thể thay đổi. Dùng `ansible-config list` để tra khóa hợp lệ tại chính môi trường của bạn. Trong các phiên bản hiện hành, tùy chọn đường dẫn collection trong INI là `collections_path`; tránh sao chép ví dụ cũ có tên đã thay đổi mà không kiểm tra.

### Đường dẫn tương đối được hiểu từ đâu?

Với **nhiều** tùy chọn kiểu đường dẫn trong `ansible.cfg`, Ansible diễn giải đường dẫn tương đối dựa trên **thư mục chứa file cấu hình đã nạp**. Do đó, nếu file nằm ở `/home/dev/web-automation/ansible.cfg`, giá trị `roles_path = ./roles` thường chỉ đến `/home/dev/web-automation/roles`.

Quy tắc này không có nghĩa là *mọi* đường dẫn bạn thấy trên dòng lệnh, trong playbook hoặc inventory đều dựa trên `ansible.cfg`. Các loại đường dẫn khác tuân theo quy tắc riêng. Nếu không chắc, hãy kiểm tra giá trị hiệu lực bằng `ansible-config dump` và thử lệnh theo đúng thư mục chạy thực tế.

Một số cấu hình hỗ trợ macro `{{CWD}}` để trỏ tới thư mục làm việc, nhưng lạm dụng nó có thể khiến cùng một lệnh cho kết quả khác nhau khi được gọi từ nơi khác. Cấu hình dự án nên ưu tiên đường dẫn có điểm neo ổn định.

### Tạo file cấu hình mẫu theo phiên bản Ansible đang cài

Ansible có thể tạo tài liệu mẫu gồm các tùy chọn đang hỗ trợ:

```bash
ansible-config init --disabled
ansible-config list
```

Lệnh `init --disabled` xuất mẫu ra standard output; khi thật sự cần sinh một tệp mới, có thể chuyển hướng output vào một đường dẫn **chưa tồn tại**. Trong dự án, nên bắt đầu với cấu hình nhỏ như ví dụ trên để tránh mang theo hàng trăm giá trị mặc định không cần thiết.

## 5. Xác nhận Ansible đang nạp đúng cấu hình

Sau khi lưu `ansible.cfg`, chuyển vào **thư mục gốc dự án** và chạy:

```bash
cd /home/dev/web-automation
ansible --version
ansible-config view
ansible-config dump --only-changed
ansible-inventory --graph
```

Ý nghĩa từng lệnh:

1. `ansible --version`: hiển thị phiên bản, vị trí executable và đường dẫn *config file* mà Ansible đang dùng. Đây thường là kiểm tra đầu tiên khi có hiện tượng không đọc `ansible.cfg` của dự án.
2. `ansible-config view`: hiển thị nội dung file cấu hình đang được chọn, giúp đối chiếu với file bạn vừa sửa.
3. `ansible-config dump --only-changed`: hiển thị các thiết lập hiệu lực khác mặc định cùng thông tin nguồn, hữu ích khi có biến môi trường ghi đè.
4. `ansible-inventory --graph`: kiểm tra Ansible đọc được inventory và nhóm host dự kiến mà chưa chạy playbook trên máy đích.

Để kiểm tra cú pháp playbook và dự đoán thay đổi:

```bash
ansible-playbook playbooks/site.yml --syntax-check
ansible-playbook playbooks/site.yml --check --diff --limit webservers
```

Hai lệnh trên giả định `playbooks/site.yml` đã tồn tại. `--check` và `--diff` chỉ cho kết quả đầy đủ với những module hỗ trợ; chúng không thay thế kiểm thử thực tế. Khi xử lý tệp chứa bí mật, tránh để `--diff` lộ nội dung vào terminal hoặc log CI; cân nhắc `no_log` cho các task nhạy cảm.

### Bằng chứng quan trọng nhất: cấu hình hiệu lực

Đọc trực tiếp `ansible.cfg` cho biết **ý định cấu hình**. `ansible-config dump --only-changed` cho biết **giá trị đang được Ansible chọn**. Hai kết quả có thể khác nhau do biến môi trường; vì vậy kiểm tra file bằng mắt là chưa đủ khi điều tra lỗi.

Ví dụ trong cùng terminal:

```bash
export ANSIBLE_FORKS=3
ansible-config dump --only-changed
```

Lúc này cấu hình `forks = 10` trong tệp có thể bị ghi đè thành `3` ở lớp biến môi trường. Khi kết thúc thử nghiệm, chạy `unset ANSIBLE_FORKS` để đưa terminal về trạng thái ban đầu.

## 6. Phân biệt thứ tự ưu tiên giữa các nguồn cấu hình

Có hai câu hỏi khác nhau:

- **File nào được chọn?** Áp dụng thứ tự `ANSIBLE_CONFIG` → `./ansible.cfg` → `~/.ansible.cfg` → `/etc/ansible/ansible.cfg`.
- **Giá trị nào có hiệu lực?** Với những thiết lập có nhiều nguồn, còn phải xét biến môi trường, tùy chọn CLI, playbook keyword và biến inventory/playbook.

Theo quy tắc ưu tiên chung của Ansible, khi nhiều nguồn thực sự điều khiển **cùng một hành vi**, thứ tự thường đi từ thấp đến cao:

```text
ansible.cfg
    ↓
Biến môi trường ANSIBLE_*
    ↓
Tùy chọn dòng lệnh tương ứng
    ↓
Playbook keywords
    ↓
Variables (ví dụ biến kết nối trong inventory)
    ↓
Direct assignment (nếu API/plugin cho phép)
```

Không phải thiết lập nào cũng có đủ tất cả các lớp trên. Một số tùy chọn được phép ghi đè ở CLI, một số lại chỉ có dạng cấu hình hoặc biến; các quy tắc bên trong cùng một lớp có thể có chi tiết riêng.

Ví dụ:

- `inventory = ./inventories/dev/hosts.yml` trong `ansible.cfg` có thể được thay bằng `ansible-playbook -i inventories/prod/hosts.yml ...`.
- `remote_user = deploy` (nếu khai báo trong `[defaults]`) có thể không quyết định tài khoản cuối cùng nếu inventory khai báo `ansible_user` cho host.
- `become = False` trong `[privilege_escalation]` có thể được playbook ghi đè bằng `become: true` tại play hoặc task thích hợp.

Vì vậy, khi xử lý sự cố SSH hoặc quyền truy cập, đừng chỉ nhìn vào `ansible.cfg`: hãy kiểm tra cả biến kết nối trong inventory, CLI và nội dung playbook.

## 7. Dùng chung một dự án cho dev, staging và production

Một `ansible.cfg` có thể phục vụ nhiều môi trường với **inventory được chọn rõ khi chạy**. Giả sử cấu hình mặc định dùng dev, khi triển khai production:

```bash
cd /home/dev/web-automation
ansible-inventory -i inventories/prod/hosts.yml --graph
ansible-playbook -i inventories/prod/hosts.yml playbooks/site.yml \
  --limit webservers --check --diff
```

Sau khi xem trước và kiểm tra, chạy thật cần được thực hiện theo quy trình triển khai của đội, với inventory và phạm vi host được chỉ định chính xác. Có thể tách quy trình production thành entry point riêng để tránh người vận hành vô tình quên `-i`.

Nếu muốn một tác vụ CI luôn dùng đúng file cấu hình dù runner bắt đầu từ thư mục khác, chỉ định `ANSIBLE_CONFIG` bằng đường dẫn tuyệt đối hoặc đặt bước `cd` vào thư mục dự án:

```bash
export ANSIBLE_CONFIG=/workspace/web-automation/ansible.cfg
ansible --version
ansible-config dump --only-changed
ansible-inventory -i /workspace/web-automation/inventories/prod/hosts.yml --graph
```

Ví dụ trên giả định dự án nằm ở `/workspace/web-automation` trên runner Linux. Thư mục thực tế phụ thuộc hệ thống CI. Với đường dẫn chỉ định trực tiếp trên CLI như `-i`, nên dùng đường dẫn tuyệt đối hoặc kiểm soát working directory của job để tránh sai lệch.

**Không nên coi tên file `ansible.cfg` là cơ chế cách ly môi trường tuyệt đối.** Điều quan trọng là xác minh đầy đủ tổ hợp: file cấu hình đang dùng, inventory được chọn, biến môi trường được nạp, giới hạn host và tham số playbook.

### Pin phụ thuộc Ansible và collections

Thiết lập `collections_path = ./collections` chỉ quyết định một **nơi tìm** nội dung collection. Nó không tự tải dependencies hoặc bảo đảm các thành viên dùng cùng phiên bản. Để tái lập môi trường:

- Khai báo collection cần dùng và phiên bản được chấp nhận trong `collections/requirements.yml`.
- Cài dependencies trong môi trường làm việc hoặc CI bằng `ansible-galaxy collection install -r collections/requirements.yml -p ./collections`.
- Đồng bộ phiên bản `ansible-core` / Python giữa máy phát triển và pipeline bằng công cụ quản lý môi trường phù hợp.

Collection cài bằng `-p ./collections` thường nằm bên dưới `./collections/ansible_collections/`. Để phát hiện lỗi thiếu module, dùng `ansible-galaxy collection list` và `ansible-doc <namespace.collection.module>`. Việc sử dụng tên đầy đủ của module (*FQCN*) trong playbook giúp giảm nhầm lẫn giữa các collection.

## 8. Các lựa chọn cấu hình cần thận trọng về bảo mật

`ansible.cfg` có thể ảnh hưởng mạnh đến cách Ansible tìm plugin, kết nối máy từ xa và hiển thị log. Vì vậy, chỉ dùng tệp cấu hình từ nguồn đáng tin và nên lưu nó dưới quản lý phiên bản giống mã nguồn tự động hóa.

**Giữ kiểm tra SSH host key:** tắt `host_key_checking` có thể loại bỏ một số thông báo kết nối ban đầu, nhưng cũng làm giảm khả năng phát hiện giả mạo máy chủ. Giữ `host_key_checking = True`, quản lý `known_hosts` và xác minh dấu vân tay máy chủ đúng quy trình.

**Không ghi bí mật vào file cấu hình commit lên Git:** mật khẩu SSH, mật khẩu nâng quyền, token API hay khóa giải mã Vault không nên nằm dưới dạng plaintext trong `ansible.cfg` hoặc `group_vars` công khai. Sử dụng Ansible Vault để mã hóa dữ liệu lưu trữ và cơ chế cung cấp secret phù hợp của tổ chức. Vault bảo vệ dữ liệu **khi lưu**, nên cần tránh để dữ liệu lộ qua output, callback hoặc log khi chạy.

**Không tắt thông tin thay đổi chỉ để đầu ra gọn:** `--check` và `--diff` giúp dự đoán tác động nhưng có giới hạn. Với thay đổi nhạy cảm, phải kiểm tra riêng các task có `no_log`, module không hỗ trợ check mode hoặc hành vi phụ thuộc dữ liệu tại thời điểm chạy.

**Cẩn thận với quyền của thư mục dự án:** ngay cả khi không có mật khẩu, một tệp `ansible.cfg` bị người khác sửa có thể dẫn Ansible đến plugin hoặc đường dẫn khác. Không chạy dự án từ thư mục công cộng có quyền ghi cho tất cả người dùng.

**Tránh áp đặt nâng quyền toàn cục khi không cần:** `become = True` có thể phù hợp với dự án chuyên quản trị hệ thống, nhưng cũng làm mọi playbook trong phạm vi mặc định có khả năng chạy với quyền cao hơn. Việc chỉ định `become: true` ở nơi cần thiết thường dễ kiểm soát và đánh giá hơn.

## 9. Những lỗi thường gặp và cách điều tra

| Triệu chứng | Khả năng xảy ra | Cách xác minh / sửa |
| --- | --- | --- |
| Sửa `ansible.cfg` nhưng hành vi không đổi | Ansible đang nạp tệp khác | Xem `ansible --version` và `ansible-config view`; kiểm tra CWD và `ANSIBLE_CONFIG` |
| Lệnh chạy trong terminal đúng, CI chạy sai inventory | Runner có working directory hoặc biến môi trường khác | Ghi rõ `ANSIBLE_CONFIG`, `-i`, in `ansible --version` và inventory graph ở bước preflight |
| `roles_path` hoặc `collections_path` không tìm thấy nội dung | Bố cục thư mục hoặc đường dẫn cấu hình chưa đúng; dependency chưa cài | Kiểm tra `ansible-config dump --only-changed`, danh sách role/collection và vị trí cài |
| Dự án đặt trong thư mục mount có quyền rộng | Ansible bỏ qua `./ansible.cfg` vì thư mục world-writable | Sửa quyền hoặc cấu hình mount, di chuyển dự án đến nơi đáng tin |
| Đã chỉnh `forks` nhưng thực thi vẫn ít host song song | Có biến `ANSIBLE_FORKS`, CLI hoặc hạn chế từ playbook | Kiểm tra giá trị hiệu lực, tham số `--forks` và `serial` |
| Không thể SSH dù `remote_user` đã đúng | Inventory có `ansible_user` khác hoặc thông tin host/key sai | Đối chiếu biến host, tài khoản được phép truy cập và log kết nối |
| `--check` không báo thay đổi nhưng chạy thật lại thay đổi | Module không hỗ trợ check mode đầy đủ hoặc phụ thuộc state được tạo ở task trước | Thử nghiệm trên staging, quan sát kết quả thực tế và điều kiện từng task |
| Không nhận cấu hình mới trên một máy nhóm | Host vars/group vars khác với giả định | Kiểm tra inventory, nguồn biến, điều kiện `when` và giới hạn `--limit` |

Khi điều tra, thực hiện theo thứ tự **file đang được nạp → giá trị hiệu lực → inventory và biến host → playbook/role → kết quả thực thi**. Cách này giúp tránh sửa nhầm một lớp cấu hình trong khi giá trị thực tế đến từ lớp khác.

## 10. Bài thực hành ngắn

Giả sử có hai nhóm máy phát triển và sản xuất, hãy thực hành trên các máy thử nghiệm do bạn quản lý.

1. Tạo thư mục `web-automation`, đặt `ansible.cfg` với `inventory = ./inventories/dev/hosts.yml`, `forks = 5` và `host_key_checking = True`.
2. Tạo inventory phát triển có nhóm `webservers`, sau đó chạy `ansible-inventory --graph` để kiểm tra cấu trúc.
3. Chạy `ansible --version` và `ansible-config dump --only-changed`; ghi lại file cấu hình được chọn và giá trị `forks`.
4. Tạm xuất `ANSIBLE_FORKS=2` rồi xem lại kết quả `ansible-config dump --only-changed`. Giải thích vì sao giá trị trong tệp không đổi nhưng giá trị hiệu lực đổi. Xóa biến sau khi thử.
5. Đứng ở thư mục khác, chạy `ansible --version` và kiểm tra xem file của dự án còn được chọn không. Sau đó chỉ định `ANSIBLE_CONFIG` tới file dự án và kiểm tra lại.
6. Tạo thêm inventory giả lập production, dùng `-i` để kiểm tra đúng nhóm host mà không thực thi playbook lên máy thật.

**Câu hỏi tự kiểm tra**

- Một máy có `~/.ansible.cfg` và dự án có `./ansible.cfg`. Khi đứng ở gốc dự án, file nào có ưu tiên? → `./ansible.cfg` nếu không có `ANSIBLE_CONFIG` hợp lệ ghi đè và thư mục đủ an toàn.
- Đặt `ANSIBLE_CONFIG` trỏ đến tệp khác rồi chạy playbook từ thư mục dự án. Ansible đọc tệp nào? → Tệp được chỉ định bởi `ANSIBLE_CONFIG`.
- Thêm `forks = 20` vào `ansible.cfg` rồi export `ANSIBLE_FORKS=4`. Giá trị nào thường có hiệu lực? → `4`, vì biến môi trường ghi đè cấu hình trong tệp.
- Vì sao nên kiểm tra `ansible --version` trước khi chạy production? → Để xác minh tệp cấu hình được nạp đúng, giảm nguy cơ chạy với mặc định hoặc cấu hình của môi trường khác.
- `ansible.cfg` có tự mã hóa mật khẩu trong inventory không? → Không. Cần sử dụng Vault hoặc một cơ chế quản lý secret phù hợp.

Khi thiết lập Ansible theo phạm vi dự án, điều quan trọng nhất là **làm cho giá trị mặc định được lưu cùng dự án, việc chọn môi trường có chủ đích và trạng thái cấu hình hiệu lực có thể kiểm chứng**. Đây là nền tảng để nhóm sử dụng chung inventory, playbook, roles, collections, Vault và quy trình kiểm tra thay đổi mà vẫn triển khai nhất quán trên nhiều máy.

## Tài liệu tham khảo chính thức

- [Ansible — Configuring Ansible](https://docs.ansible.com/projects/ansible/latest/intro_configuration.html)
- [Ansible — Configuration Settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — ansible-config command](https://docs.ansible.com/projects/ansible/latest/cli/ansible-config.html)
