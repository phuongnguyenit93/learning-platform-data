# Tra cứu cấu hình bằng ansible-config và tài liệu bằng ansible-doc

## 1. Vì sao cần hai công cụ tra cứu?

Khi vận hành Ansible, có hai nhóm câu hỏi thường gặp:

- **“Ansible đang được cấu hình như thế nào?”** Ví dụ: Ansible đọc `ansible.cfg` nào, inventory mặc định ở đâu, có bao nhiêu tiến trình chạy song song, hoặc biến môi trường nào đang thay đổi cấu hình.
- **“Module hoặc plugin này dùng như thế nào?”** Ví dụ: `ansible.builtin.copy` cần tham số gì, plugin `ssh` hoạt động ra sao, cách viết một task hợp lệ, hoặc lookup plugin cung cấp dữ liệu gì.

Ansible cung cấp hai lệnh tích hợp chạy trên **control node** để trả lời trực tiếp các câu hỏi đó:

| Công cụ | Mục đích chính | Câu hỏi điển hình |
| --- | --- | --- |
| `ansible-config` | Liệt kê và kiểm tra thiết lập cấu hình, giá trị mặc định, giá trị hiện tại và nguồn thiết lập | “Giá trị `DEFAULT_FORKS` hiện là bao nhiêu, vì sao?” |
| `ansible-doc` | Hiển thị tài liệu của module, plugin, keyword và các thành phần có sẵn trong môi trường Ansible | “Module `ansible.builtin.template` yêu cầu `src` và `dest` như thế nào?” |

Bài học thuộc chương **Môi trường** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Việc tra cứu chính xác hai nguồn thông tin này là nền tảng trước khi làm việc với inventory, playbook, module, Jinja2, roles, collections, Vault hoặc triển khai thay đổi đồng loạt trên nhiều máy.

> **Điểm cần nhớ:** `ansible-config` mô tả *cấu hình của quá trình chạy Ansible*; `ansible-doc` mô tả *cách sử dụng thành phần Ansible*. Không công cụ nào tự động thay đổi cấu hình trên managed node khi bạn chỉ dùng các lệnh tra cứu trong bài này.

## 2. Kiểm tra môi trường trước khi tra cứu

Mở terminal **trên control node** có cài `ansible-core` hoặc gói `ansible`, rồi kiểm tra:

```bash
# Phiên bản và thông tin môi trường chạy
ansible --version

# Trợ giúp và phiên bản của công cụ cấu hình
ansible-config --help
ansible-config --version

# Trợ giúp và phiên bản của công cụ tài liệu
ansible-doc --help
ansible-doc --version
```

Kết quả `ansible --version` thường chứa phiên bản `ansible-core`, vị trí `config file` đang nhận diện, thư mục module và đường dẫn executable. Điều này hữu ích khi một máy có nhiều môi trường Python, virtual environment hoặc Execution Environment: một câu lệnh chạy trong môi trường khác có thể nhìn thấy **bộ cấu hình và collection khác**.

Ví dụ minh họa (giá trị đường dẫn và phiên bản có thể khác):

```text
ansible [core X.Y.Z]
  config file = /home/operator/project/ansible.cfg
  ...
```

Nếu `ansible` hoặc `ansible-doc` không được nhận diện, trước tiên kiểm tra môi trường cài đặt và PATH đang sử dụng. Không nên đoán các tham số của bản Ansible đang chạy chỉ dựa vào hướng dẫn của một phiên bản khác.

## 3. Ansible chọn file ansible.cfg nào?

Ansible có thể lấy thiết lập từ file cấu hình định dạng INI, biến môi trường, tùy chọn CLI, keyword trong playbook và biến Ansible. Riêng **chọn file `ansible.cfg`**, Ansible tìm theo thứ tự:

1. Đường dẫn được chỉ định trong biến môi trường `ANSIBLE_CONFIG`, nếu có.
2. File `ansible.cfg` trong **thư mục làm việc hiện tại**.
3. File `~/.ansible.cfg` trong home directory.
4. File `/etc/ansible/ansible.cfg`.

Ansible chọn **file đầu tiên tìm thấy**, không tự gộp các file trên. Một lưu ý bảo mật: trong điều kiện thông thường, Ansible bỏ qua `ansible.cfg` nằm trong thư mục làm việc có quyền ghi cho mọi người (`world-writable`). Nếu dùng `ANSIBLE_CONFIG` để chọn file tường minh thì cần bảo đảm đường dẫn và quyền file được kiểm soát.

Sơ đồ tra cứu:

```mermaid
flowchart TD
    A["Khởi chạy Ansible trên control node"] --> B{"Có ANSIBLE_CONFIG?"}
    B -->|Có| C["Dùng file được chỉ định"]
    B -->|Không| D{"Có ansible.cfg ở CWD<br/>và thư mục an toàn?"}
    D -->|Có| E["Dùng ./ansible.cfg"]
    D -->|Không| F{"Có ~/.ansible.cfg?"}
    F -->|Có| G["Dùng ~/.ansible.cfg"]
    F -->|Không| H{"Có /etc/ansible/ansible.cfg?"}
    H -->|Có| I["Dùng /etc/ansible/ansible.cfg"]
    H -->|Không| J["Dùng giá trị mặc định<br/>và các nguồn cấu hình khác"]
```

Thứ tự trên **chỉ áp dụng khi chọn file cấu hình**. Trong nhóm thiết lập cấu hình, biến môi trường liên quan thường ưu tiên hơn giá trị trong `ansible.cfg`; nhiều hành vi lại còn có thể bị ghi đè bởi tham số dòng lệnh, keyword trong playbook hoặc biến của host. Vì thế, nhìn vào một file `ansible.cfg` chưa đủ để kết luận cách mọi task sẽ thực thi.

## 4. Tra cứu bằng ansible-config

### 4.1. Năm thao tác chính

Cú pháp tổng quát:

```bash
ansible-config <action> [options]
```

| Action | Công dụng | Lệnh điển hình |
| --- | --- | --- |
| `list` | Xem các thiết lập được hỗ trợ, mô tả, kiểu dữ liệu, giá trị mặc định và cách cấu hình | `ansible-config list` |
| `dump` | Xem giá trị cấu hình hiện tại sau khi xử lý nguồn cấu hình liên quan | `ansible-config dump` |
| `view` | Xem nội dung file cấu hình được chọn | `ansible-config view` |
| `init` | Sinh bản mẫu cấu hình để tham khảo | `ansible-config init --disabled` |
| `validate` | Kiểm tra cấu hình bằng cơ chế xác thực của phiên bản Ansible đang dùng | `ansible-config validate` |

Những action này có thể hỗ trợ thêm `-c`/`--config` để chỉ định file cấu hình; `list`, `dump`, `init` và `validate` hỗ trợ tùy chọn định dạng; một số action hỗ trợ `-t`/`--type` để tập trung vào loại plugin. Kiểm tra `ansible-config <action> --help` để biết tùy chọn phù hợp phiên bản hiện tại.

### 4.2. list: “Có những thiết lập nào?”

```bash
# Liệt kê các cấu hình Ansible có thể hỗ trợ
ansible-config list

# Giới hạn vào nhóm cấu hình lõi (base)
ansible-config list -t base

# Tập trung vào loại plugin kết nối
ansible-config list -t connection
```

Đầu ra `list` hữu ích khi bạn muốn tìm **tên cấu hình chính xác**, mô tả, giá trị mặc định, khóa INI và biến môi trường tương ứng. Ví dụ, cấu hình liên quan số worker song song có tên nội bộ `DEFAULT_FORKS`, được khai báo thông qua khóa `forks` trong `[defaults]` hoặc biến môi trường phù hợp.

Tùy chọn `-t` liên quan **loại cấu hình/plugin**, không phải hostname hay nhóm inventory. Danh sách cấu hình được hiển thị có thể phụ thuộc phiên bản Ansible và các plugin/collection đã cài.

### 4.3. dump: “Giá trị nào đang có hiệu lực trong lớp cấu hình?”

```bash
# Xem toàn bộ giá trị cấu hình đang được tải
ansible-config dump

# Chỉ hiện mục khác giá trị mặc định, thuận tiện khi điều tra
ansible-config dump --only-changed

# Xem cấu hình dựa trên một file chỉ định
ansible-config dump -c ./ansible.cfg

# Xem thiết lập của loại plugin kết nối
ansible-config dump -t connection
```

Một số dòng đầu ra có thể có hình thức như sau (**chỉ là minh họa**, giá trị và cách ghi nguồn có thể thay đổi theo phiên bản):

```text
DEFAULT_FORKS(default) = 5
DEFAULT_HOST_LIST(/path/to/ansible.cfg) = ['/path/to/inventory.ini']
```

Phần trong ngoặc giúp nhận biết nguồn giá trị, chẳng hạn mặc định, file cấu hình hoặc biến môi trường. Dùng `--only-changed` khi bạn muốn giảm nhiễu và xác định các thiết lập đang khác mặc định.

**Giới hạn quan trọng:** `ansible-config dump` phản ánh lớp **configuration settings** mà Ansible đang nạp. Nó **không mô phỏng toàn bộ ngữ cảnh của một task hoặc host**. Ví dụ, `ansible_user` đặt trong inventory có thể ghi đè cấu hình tài khoản kết nối, và `-i` khi chạy playbook có thể thay đổi inventory được dùng. Muốn điều tra hành vi theo host, cần kiểm tra thêm inventory, playbook, biến và tham số thực thi.

### 4.4. view: “Nội dung file cấu hình được chọn là gì?”

```bash
# Hiện nội dung file cấu hình hiện tại, nếu có
ansible-config view

# Xem một file cụ thể
ansible-config view -c ./ansible.cfg
```

Lệnh này trả lời “file chứa gì?”; `dump` phù hợp hơn khi cần biết “giá trị cấu hình đang được Ansible hiểu như thế nào?”. Nếu giá trị trong file khác giá trị do `dump` báo, hãy kiểm tra biến môi trường, đường dẫn file đang được chọn và nguồn cấu hình có ưu tiên cao hơn.

### 4.5. init: “Tạo bản mẫu ansible.cfg như thế nào?”

```bash
# Tạo mẫu ở file mới để xem các lựa chọn cấu hình
ansible-config init --disabled > ansible-reference.cfg

# Tạo mẫu rộng hơn, bao gồm thiết lập của các loại plugin
ansible-config init --disabled -t all > ansible-all-reference.cfg
```

`--disabled` khiến các mục được comment, giúp bạn xem chú thích và chọn các khóa cần bật. Hai lệnh trên **ghi file ở thư mục hiện tại** và shell có thể ghi đè file cùng tên; chỉ dùng các tên đích chưa tồn tại hoặc đã được chủ động chuẩn bị. Đừng sao chép toàn bộ bản mẫu thành cấu hình hoạt động nếu không hiểu từng thiết lập: cấu hình tối thiểu dễ bảo trì hơn.

Ví dụ một `ansible.cfg` nhỏ cho dự án:

```ini
[defaults]
inventory = ./inventory.ini
forks = 10
roles_path = ./roles
```

Với nhiều thiết lập dạng đường dẫn, Ansible diễn giải đường dẫn tương đối dựa trên vị trí file `ansible.cfg` đã chọn. Quy tắc có ngoại lệ theo từng cấu hình; hãy kiểm tra định nghĩa cụ thể qua `ansible-config list` hoặc tài liệu tương ứng.

### 4.6. validate: “File cấu hình có vấn đề không?”

```bash
# Kiểm tra cấu hình đang được chọn
ansible-config validate

# Kiểm tra một file được chỉ định rõ
ansible-config validate -c ./ansible.cfg
```

Action `validate` xuất hiện trong các phiên bản Ansible hiện hành; nếu bản đang cài không có action này, hãy kiểm tra `ansible-config --help` và dùng các cơ chế kiểm tra mà bản đó hỗ trợ. Việc kiểm tra cấu hình không thay thế `ansible-playbook --syntax-check`, kết nối thực tế, xác minh quyền hoặc chạy thử thay đổi.

## 5. Thực hành phân biệt file cấu hình và giá trị hiện tại

Giả sử dự án có cấu hình:

```ini
# ansible.cfg
[defaults]
inventory = ./inventory.ini
forks = 10
```

Trên Linux/macOS, thực hiện ở thư mục dự án:

```bash
# Xác nhận Ansible đang chọn file nào
ansible --version

# Xem nội dung file vừa chọn
ansible-config view

# Xem các thiết lập thay đổi so với mặc định
ansible-config dump --only-changed

# Chỉ dùng một giá trị biến môi trường cho lần gọi cụ thể
ANSIBLE_FORKS=3 ansible-config dump --only-changed
```

Ở lệnh cuối, `ANSIBLE_FORKS` được đặt cho **tiến trình lệnh đó**; giá trị `forks` trong file không đổi. Đây là một thí nghiệm để thấy biến môi trường có thể ghi đè thiết lập từ file. Vì đầu ra có thể dài, bạn có thể lọc thủ công mục `DEFAULT_FORKS`. Việc định dạng câu lệnh đặt biến môi trường trong ví dụ theo chuẩn shell POSIX; PowerShell và các shell khác có cú pháp đặt biến riêng.

**Điểm dễ nhầm:** `-c` của `ansible-config dump -c ./ansible.cfg` nghĩa là **chỉ định file cấu hình**. Trong `ansible-playbook -c ssh`, `-c` lại mang ý nghĩa **connection type**. Luôn đối chiếu trợ giúp của chính lệnh đang chạy.

## 6. Tra cứu bằng ansible-doc

### 6.1. Tra cứu module mặc định

`ansible-doc` đọc tài liệu đi kèm những plugin/module mà môi trường Ansible **có khả năng tìm thấy**. Mặc định, loại được tra cứu là `module`:

```bash
# Liệt kê module và mô tả ngắn
ansible-doc -l

# Tương đương, nêu rõ loại module
ansible-doc -t module -l

# Đọc toàn bộ tài liệu module dùng để sao chép file
ansible-doc ansible.builtin.copy

# Xem dạng snippet thuận tiện chèn vào playbook
ansible-doc -s ansible.builtin.copy
```

Tài liệu module thường có phần mô tả, danh sách **options** (tham số), kiểu dữ liệu, bắt buộc hay không, giá trị mặc định, ghi chú, ví dụ và **return values** (giá trị trả về). Không phải mọi module có cấu trúc đầu ra hoàn toàn giống nhau.

Khi tìm một module, hãy chú ý:

1. **Tên đầy đủ (FQCN):** `ansible.builtin.copy`, `ansible.builtin.template` hay `ansible.builtin.apt`. FQCN giúp làm rõ module thuộc collection nào.
2. **Tham số bắt buộc:** ví dụ `dest` của `ansible.builtin.copy`, và những điều kiện giữa `src` với `content`.
3. **Kiểu và giá trị hợp lệ:** `bool`, `path`, `list`, các lựa chọn như `present`/`absent` tùy module.
4. **Idempotency, check mode, diff mode:** mức hỗ trợ là đặc tính **của từng module**, không được giả định giống nhau.
5. **Yêu cầu runtime:** chẳng hạn nhiều module Linux cần Python trên managed node; một số plugin có logic thực thi trên control node.

### 6.2. Đọc snippet và chuyển thành task đúng ngữ cảnh

`ansible-doc -s` cho snippet của các loại plugin được hỗ trợ, gồm module; snippet không phải lúc nào cũng là một playbook hoàn chỉnh. Ví dụ tự xây dựng sau khi tra cứu `ansible.builtin.copy`:

```yaml
---
- name: Quan ly file cau hinh tren web server
  hosts: web
  become: true
  tasks:
    - name: Trien khai cau hinh ung dung
      ansible.builtin.copy:
        src: files/app.conf
        dest: /etc/myapp/app.conf
        owner: root
        group: root
        mode: '0644'
```

Trong ví dụ này, `src` là nguồn file phía control node (trong ngữ cảnh của task), `dest` là đường dẫn trên managed node. Người học có thể đọc `ansible-doc ansible.builtin.copy` để kiểm tra các tùy chọn liên quan symlink, backup, checksum, quyền file và mức hỗ trợ `--check`/`--diff`. Thư mục đích `/etc/myapp` cần tồn tại hoặc được tạo bằng task phù hợp.

Để tra cứu module dựng cấu hình bằng Jinja2:

```bash
ansible-doc ansible.builtin.template
ansible-doc -s ansible.builtin.template
```

Đọc phần `src` và `dest` rồi phân biệt: `template` **render nội dung Jinja2** thành file ở máy đích; `copy` sao chép nội dung theo yêu cầu module. Lựa chọn đúng module giúp playbook rõ mục đích và dễ chạy lại.

### 6.3. Chọn đúng loại plugin bằng -t

`ansible-doc` không chỉ dành cho module. Tùy chọn `-t` cho biết loại thành phần bạn muốn xem:

| Loại tra cứu | Câu lệnh ví dụ | Dùng khi |
| --- | --- | --- |
| **Module** | `ansible-doc -t module ansible.builtin.copy` | Cần biết tham số của task |
| **Connection plugin** | `ansible-doc -t connection ansible.builtin.ssh` | Tìm các tùy chọn kết nối SSH |
| **Lookup plugin** | `ansible-doc -t lookup ansible.builtin.env` | Cần lấy dữ liệu từ môi trường của control node |
| **Inventory plugin** | `ansible-doc -t inventory ansible.builtin.ini` | Xem cách parse một loại inventory |
| **Keyword** | `ansible-doc -t keyword become` | Muốn hiểu một keyword trong playbook |
| **Filter plugin** | `ansible-doc -t filter ansible.builtin.default` | Xem một bộ lọc Jinja2 |

Ví dụ khi cần tìm plugin thay vì biết sẵn tên:

```bash
# Liệt kê lookup plugin
ansible-doc -t lookup -l

# Liệt kê connection plugin
ansible-doc -t connection -l

# Tra cứu cụ thể một lookup plugin
ansible-doc -t lookup ansible.builtin.env

# Tra cứu keyword của playbook
ansible-doc -t keyword become
```

Một số loại khác được `ansible-doc` hỗ trợ có thể gồm `become`, `callback`, `strategy`, `test`, `role`, `vars`, `shell`, `cache` và nhóm plugin mạng. Danh sách chính xác phụ thuộc phiên bản; xem `ansible-doc --help`. Tùy chọn `-s` hiện được tài liệu hỗ trợ cho `module`, `lookup` và `inventory`; không nên dùng `-s` cho mọi loại plugin một cách mặc định.

### 6.4. Lọc danh sách và xuất dữ liệu cho công cụ khác

```bash
# Danh sách module được Ansible tìm thấy
ansible-doc -t module -l

# Xem tên plugin cùng đường dẫn file nguồn
ansible-doc -t module -F

# Xuất tài liệu module dưới dạng JSON
ansible-doc -t module -j ansible.builtin.copy
```

`-F` hữu ích khi một module/plugin bị trùng tên hoặc bạn cần biết nó đến từ bản cài đặt nào. `-j` giúp công cụ khác đọc cấu trúc tài liệu; JSON hiển thị mô tả module, không phản ánh giá trị thực của một host đang chạy.

Trong dự án sử dụng collections, tên ngắn có thể gây mơ hồ. Ví dụ một module thuộc `community.general` chỉ xuất hiện khi collection phù hợp đã được cài đặt và ở đường dẫn mà môi trường Ansible tìm thấy. Dùng **FQCN** khi viết playbook và tra cứu tài liệu để giảm nhầm lẫn giữa các collection.

## 7. Tình huống thực tế: cấu hình và tài liệu tác động đến playbook thế nào?

Giả sử nhóm vận hành cần triển khai hai web server qua inventory, dùng template Jinja2 và một role cài đặt Nginx. Một kỹ sư thấy máy của mình chạy song song 10 host, trong khi pipeline CI chỉ chạy 5 host; một kỹ sư khác không nhớ module `template` có hỗ trợ `mode` hay không.

Quy trình tìm nguyên nhân:

```mermaid
flowchart TD
    Q["Bắt đầu kiểm tra sự khác biệt"] --> A{"Khác hành vi chạy<br/>hay chưa rõ cú pháp task?"}
    A -->|"Khác hành vi chạy"| B["ansible --version<br/>ansible-config view"]
    B --> C["ansible-config dump --only-changed"]
    C --> D["Kiểm tra file, biến môi trường,<br/>CLI, inventory và biến host"]
    A -->|"Chưa rõ cú pháp task"| E["ansible-doc -t module ansible.builtin.template"]
    E --> F["Xem options, examples, return values"]
    F --> G["Viết task theo FQCN và<br/>kiểm tra playbook"]
    D --> H["Đối chiếu kết quả trên môi trường dự kiến"]
    G --> H
```

Kết quả tra cứu được kết hợp:

- Với vấn đề số tiến trình, `ansible-config dump` cho biết giá trị `forks` trong lớp cấu hình và nguồn liên quan; cần kiểm tra thêm tham số `-f`/`--forks` của `ansible-playbook` vì CLI có thể ghi đè cấu hình.
- Với module template, `ansible-doc ansible.builtin.template` cho biết tham số và giới hạn sử dụng; kỹ sư có thể tạo task render file dưới `/etc/...` với `become` đúng quyền.
- Với roles và collections, nếu không thấy module cần dùng trong `ansible-doc -l`, cần kiểm tra bộ collection đã được cài trong môi trường điều khiển. Module nằm trong collection khác có thể có tên FQCN và yêu cầu runtime khác.
- Với dữ liệu nhạy cảm, `ansible-doc` có thể chỉ ra module nào xử lý tham số chứa mật khẩu; quản lý bí mật bằng Vault hoặc secret store và dùng `no_log: true` trong task thích hợp. Không đưa giá trị bí mật vào ví dụ hoặc output log công khai.

## 8. Các lỗi phổ biến và cách xác định nguyên nhân

| Triệu chứng | Nguyên nhân cần nghĩ đến | Bước kiểm tra |
| --- | --- | --- |
| `ansible-config view` hiển thị file khác mong đợi | `ANSIBLE_CONFIG` đang trỏ nơi khác; thư mục làm việc thay đổi | `ansible --version` để xem `config file`; kiểm tra môi trường chạy |
| Chỉnh `ansible.cfg` nhưng hành vi không đổi | Đang sửa file không được chọn, hoặc giá trị bị nguồn ưu tiên cao hơn ghi đè | `ansible-config dump --only-changed`; đối chiếu biến môi trường, CLI và biến host |
| `ansible-config dump` không thể hiện tài khoản SSH như mong đợi | Tài khoản nằm trong `ansible_user` của inventory/playbook, không đơn thuần là config lõi | Kiểm tra inventory và biến Ansible của host đang chạy |
| `ansible-doc <name>` không tìm được module | Sai FQCN, thiếu collection, khác Python environment hoặc đường dẫn collection | `ansible --version`, `ansible-doc -l`, tên collection cần cài |
| `ansible-doc -s` báo tùy chọn không hợp lệ | Plugin type không hỗ trợ snippet hoặc dùng sai tổ hợp tham số | `ansible-doc --help`, chạy `ansible-doc -t <type> <name>` đầy đủ |
| Tham số hợp lệ trên laptop nhưng lỗi trong CI | Phiên bản ansible-core, collection hoặc runtime khác nhau | Kiểm tra phiên bản, kết quả `ansible-doc` và đường dẫn plugin ở hai môi trường |
| `ansible-config validate` không được nhận diện | Bản Ansible cũ hơn hoặc cách cung cấp CLI khác | `ansible-config --help`, nâng cấp có kiểm soát hoặc dùng cách kiểm tra mà phiên bản đó hỗ trợ |

### Các ngộ nhận cần tránh

**“Đọc ansible.cfg là biết mọi thiết lập có hiệu lực.”** Cần phân biệt file đang được chọn, biến môi trường, tham số CLI, keyword và biến của host; chúng có thứ tự ưu tiên khác nhau.

**“ansible-config dump là báo cáo đầy đủ mọi biến playbook.”** `dump` nói về các thiết lập cấu hình mà công cụ quản lý. Biến inventory, `hostvars`, `extra-vars` và tham số truyền thẳng cho module cần được kiểm tra qua các nguồn riêng.

**“ansible-doc luôn liệt kê mọi module trên Internet.”** Công cụ đọc tài liệu của plugin/module tìm thấy trong môi trường cài đặt hiện tại. Tài liệu website có thể liệt kê collection mà control node chưa cài.

**“ansible-doc -s tạo playbook chạy được ngay.”** Snippet là khung tham số; còn cần `hosts`, vị trí task, biến, quyền, files/templates liên quan và kiểm tra thực tế.

**“Kiểm tra cấu hình xong là đủ an toàn để triển khai.”** Vẫn cần đối chiếu inventory, dùng `--syntax-check`, `--check`/`--diff` khi module hỗ trợ, giới hạn phạm vi và xác minh kết quả.

## 9. Bài thực hành tự kiểm chứng

Thực hành trong một thư mục thử nghiệm trên control node có Ansible. Mỗi bước cho ra một bằng chứng quan sát được:

1. Chạy `ansible --version` và ghi lại đường dẫn `config file`, phiên bản `ansible-core`.
2. Dùng `ansible-config list` tìm cấu hình `DEFAULT_FORKS`; xác định khóa INI và biến môi trường tương ứng.
3. Chuẩn bị một file `ansible.cfg` nhỏ với `forks = 10`; dùng `ansible-config dump -c ./ansible.cfg --only-changed` để tìm giá trị nhận được. Không ghi đè file của dự án đang dùng.
4. Chạy lại với biến môi trường `ANSIBLE_FORKS` khác giá trị trong file, quan sát nguồn và giá trị khi `dump` hiển thị.
5. Dùng `ansible-doc ansible.builtin.copy` và `ansible-doc -s ansible.builtin.copy` để xác định `src`, `dest`, `mode`, rồi tự viết một task triển khai file có quyền rõ ràng.
6. Dùng `ansible-doc -t lookup ansible.builtin.env` và giải thích vì sao lookup này đọc môi trường trên **control node**, không phải tự động đọc biến môi trường trên managed node.
7. Dùng `ansible-doc -t keyword become`, phân biệt keyword này với tham số module và với quyền đăng nhập ban đầu.

**Tiêu chí hoàn thành:** bạn chỉ ra được Ansible lấy file cấu hình ở đâu, phân biệt giá trị mặc định và giá trị bị ghi đè, đọc được tài liệu một module/plugin theo FQCN, và giải thích được vì sao hai control node có thể chạy cùng một playbook nhưng cho kết quả khác nhau khi cấu hình, collection hoặc phiên bản không đồng nhất.

## Tài liệu tham khảo chính thức

- [Ansible — ansible-config CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-config.html): action `list`, `dump`, `view`, `init`, `validate` và các tùy chọn.
- [Ansible — ansible-doc CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-doc.html): tra cứu module, plugin, keyword, snippet, đường dẫn và định dạng JSON.
- [Ansible — Configuration Settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): danh mục và cơ chế cấu hình.
- [Ansible — Precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): thứ tự ưu tiên của config, CLI, playbook và variables.
- [Ansible — Configuring Ansible](https://docs.ansible.com/projects/ansible/latest/intro_configuration.html): cách tạo và tổ chức `ansible.cfg`.
