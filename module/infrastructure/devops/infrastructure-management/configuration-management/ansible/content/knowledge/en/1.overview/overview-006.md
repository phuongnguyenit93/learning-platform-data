# Phân biệt ansible-core, gói Ansible, collections và nền tảng thương mại

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của `ansible-core`, gói cộng đồng `ansible`, Ansible Collections và Red Hat Ansible Automation Platform (AAP).
- Chọn cách cài đặt phù hợp với mục tiêu học tập, tự động hóa cấu hình trên vài máy hoặc vận hành ở quy mô tổ chức.
- Đọc một playbook có tên module dạng FQCN, xác định module nào thuộc lõi và module nào phải được cung cấp qua collection.
- Kiểm tra phiên bản, nguồn cài đặt và phụ thuộc khi chuyển playbook từ máy cá nhân sang môi trường chạy chung.

## 1. Bốn khái niệm thường bị gọi chung là “Ansible”

Giả sử một đội vận hành muốn quản lý cấu hình của 200 máy Linux. Họ cần một công cụ đọc *inventory*, kết nối tới máy đích, chạy *playbook* và sử dụng các module để bảo đảm trạng thái cấu hình. Khi số lượng đội sử dụng tăng, họ còn cần lịch chạy, phân quyền, quản lý thông tin xác thực và lưu vết các lần tự động hóa.

Các nhu cầu đó thuộc **hai lớp khác nhau**: lớp thực thi nội dung tự động hóa và lớp tổ chức vận hành. Trong hệ sinh thái Ansible, bốn tên sau mô tả những phạm vi khác nhau:

| Thành phần | Bản chất | Cung cấp chủ yếu | Cách thường dùng |
| --- | --- | --- | --- |
| **`ansible-core`** | Gói Python chứa ngôn ngữ và bộ máy thực thi Ansible | CLI, xử lý inventory/playbook, cơ chế kết nối, plugin và các module tích hợp | Cài `ansible-core` rồi chọn thêm collection cần thiết |
| **`ansible` (Ansible community package)** | Gói phân phối Python lớn hơn, phụ thuộc vào `ansible-core` | `ansible-core` cùng tập hợp các collection được cộng đồng tuyển chọn theo từng bản phát hành | Cài `ansible` để có sẵn nhiều module/plugin phục vụ nhiều loại hạ tầng |
| **Ansible Collection** | Đơn vị đóng gói và phát hành **nội dung tự động hóa** | Module, plugin, role, playbook và tài liệu của một namespace cụ thể | Cài từ Ansible Galaxy, Automation Hub hoặc nguồn khác; gọi qua FQCN |
| **Red Hat Ansible Automation Platform (AAP)** | Nền tảng thương mại để phát triển, chia sẻ, điều phối và quản trị automation | Automation controller, automation hub, Event-Driven Ansible, execution environments, phân quyền và khả năng quản trị | Triển khai/đăng ký nền tảng theo nhu cầu tổ chức và chính sách hỗ trợ |

**Mối quan hệ quan trọng:** collection được *nạp bởi runtime*; gói `ansible` là một cách phân phối runtime kèm nhiều collection; AAP tổ chức việc chạy và quản trị nội dung Ansible qua những môi trường thực thi được cấu hình.

```text
                         Dự án tự động hóa
          inventory + playbooks + variables + roles
                                  |
                                  v
                     ansible-core (runtime)
                        |              |
                  ansible.builtin   collections bổ sung
                                  |
                           Máy được quản lý
                      Linux, Windows, thiết bị mạng...

Gói pip "ansible": ansible-core + bộ collections do cộng đồng tuyển chọn

Ansible Automation Platform:
  controller / hub / Event-Driven Ansible / phân quyền / giám sát
                                  |
                                  v
               Execution Environment (container)
                   runtime + collections + phụ thuộc
                                  |
                                  v
                           Máy được quản lý
```

Trong bài này, “máy điều khiển” (*control node*) là nơi Ansible thực thi lệnh; “máy được quản lý” (*managed node*) là đích của playbook. Ở mô hình thông dụng, Ansible điều khiển từ xa qua SSH, WinRM hoặc giao thức phù hợp với thiết bị; việc dùng AAP không làm thay đổi định nghĩa hai vai trò đó.

## 2. `ansible-core`: phần lõi thực thi

`ansible-core` là lựa chọn tối giản khi bạn muốn kiểm soát nội dung Ansible đưa vào môi trường chạy. Nó đảm nhiệm những công việc nền tảng:

1. Đọc inventory để biết các host và nhóm host.
2. Đọc playbook YAML, triển khai task, điều kiện, vòng lặp, biến và template Jinja2.
3. Dùng connection/action/strategy plugin phù hợp để tương tác với máy đích và điều phối tác vụ.
4. Tìm và thực thi module hoặc plugin theo tên mà playbook yêu cầu.

Cài `ansible-core` vẫn có các lệnh quen thuộc như `ansible`, `ansible-playbook`, `ansible-inventory`, `ansible-doc` và `ansible-galaxy`. Bạn **không cần cài gói cộng đồng `ansible`** để chạy một playbook chỉ sử dụng nội dung tích hợp trong lõi.

Ví dụ các module tích hợp:

- `ansible.builtin.ping`: kiểm tra Ansible có thể kết nối và thực thi module trên host hay không; đây không phải ICMP ping.
- `ansible.builtin.copy`: chép nội dung hoặc tệp tới host đích.
- `ansible.builtin.template`: tạo tệp từ mẫu Jinja2.
- `ansible.builtin.apt`: quản lý gói trên hệ dùng APT.

Những module này được tham chiếu qua `ansible.builtin`. Đây là **collection tổng hợp ảo** (*synthetic collection*) do `ansible-core` cung cấp, không phải collection mà bạn cần tải từ Galaxy. `ansible.legacy` cũng là collection tổng hợp ảo, có cơ chế tra cứu plugin tương thích với cách gọi tên cũ.

Ví dụ playbook chỉ dùng lõi:

```yaml
---
- name: Tao tep cau hinh minh hoa
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Tao mot tep do Ansible quan ly
      ansible.builtin.copy:
        dest: /tmp/ansible-core-demo.txt
        content: "managed_by=ansible-core\n"
        mode: "0644"
```

Task này có thể chạy chỉ với `ansible-core` trên máy Linux hoặc macOS có thư mục `/tmp` và Python phù hợp. Tên đầy đủ `ansible.builtin.copy` chỉ rõ module được cung cấp bởi lõi.

**Giới hạn cần hiểu:** `ansible-core` không bao gồm mọi module cho AWS, thiết bị Cisco, Docker hoặc các dịch vụ chuyên biệt. Những khả năng đó có thể đến từ collection bên ngoài và các thư viện mà collection yêu cầu.

## 3. Gói `ansible`: bộ phân phối dành cho cộng đồng

Tên `ansible` xuất hiện trong nhiều ngữ cảnh. Khi nói về **gói Python có tên `ansible`**, ta đang nói tới *Ansible community package*.

Gói này:

- Có `ansible-core` làm phụ thuộc nên vẫn dùng cùng nền tảng xử lý playbook và các CLI quen thuộc.
- Đưa vào một bộ collection do cộng đồng tuyển chọn tại thời điểm phát hành; đó không phải toàn bộ collection có trên Ansible Galaxy.
- Có lịch phát hành và **hệ đánh số phiên bản riêng** so với `ansible-core`. Ví dụ theo bảng phát hành của cộng đồng trong năm 2026, dòng Ansible 15.x sử dụng `ansible-core` 2.22; không suy ra phiên bản lõi từ chữ số của gói `ansible`.

Nếu cài gói `ansible`, bạn có nhiều nội dung sẵn dùng hơn. Nhưng nó **không tự cung cấp** giao diện quản trị tập trung, lịch chạy cho nhiều nhóm, RBAC hay các dịch vụ AAP.

Hãy phân biệt:

- `pip install ansible-core`: bắt đầu với runtime và module/plugin tích hợp.
- `pip install ansible`: bắt đầu với runtime cộng một tập collection có sẵn.
- `ansible-galaxy collection install namespace.collection`: thêm hoặc cập nhật nội dung một collection từ nguồn phân phối đã cấu hình.

Một collection được cài riêng bằng `ansible-galaxy` có vòng đời độc lập. Việc nâng cấp `ansible-core` hoặc gói `ansible` không đồng nghĩa mọi collection cài riêng cũng được cập nhật theo.

## 4. Collections: mở rộng nội dung Ansible theo namespace

Một collection đóng gói nội dung dưới dạng tên `namespace.collection`. Ví dụ:

| Collection | Ví dụ FQCN | Mục đích minh họa |
| --- | --- | --- |
| `ansible.builtin` | `ansible.builtin.copy` | Module có sẵn trong `ansible-core` |
| `community.general` | `community.general.ini_file` | Quản lý tham số trong tệp INI |
| `ansible.posix` | `ansible.posix.authorized_key` | Quản lý public key SSH trên hệ POSIX |
| `cisco.ios` | `cisco.ios.ios_config` | Tự động hóa cấu hình thiết bị Cisco IOS |

Ba phần của tên **`namespace.collection.plugin`** lần lượt chỉ không gian tên, collection và tên nội dung cụ thể. Cách gọi này là *Fully Qualified Collection Name* (**FQCN**).

Collection do tác giả tạo có thể có cấu trúc nguồn như sau (chỉ là ví dụ):

```text
my_namespace/
  my_collection/
    galaxy.yml
    plugins/
      modules/
      filter/
      lookup/
    roles/
    playbooks/
    docs/
```

Không phải collection nào cũng có đầy đủ mọi thư mục. Collection có thể chứa module, role, plugin (filter, lookup, inventory, connection...), playbook và tài liệu. **Collection không phải là một bản cài `ansible-core` riêng**: nội dung của nó cần runtime tương thích để thực thi.

### Cài và khai báo phụ thuộc

Để thử riêng một collection:

```bash
ansible-galaxy collection install community.general
ansible-galaxy collection list
ansible-doc -t module community.general.ini_file
```

Trong dự án, hãy khai báo các collection cần thiết bằng `requirements.yml`:

```yaml
---
collections:
  - name: community.general
  - name: ansible.posix
```

Sau đó cài chúng:

```bash
ansible-galaxy collection install -r requirements.yml
```

Ví dụ trên phù hợp để khám phá; khi dùng trong CI/CD và production, hãy **chốt phiên bản collection đã kiểm thử** qua khóa `version` trong `requirements.yml` và kiểm tra phiên bản `ansible-core` tương thích. Đối với các tổ chức, cần quản lý thêm phiên bản Python, gói hệ điều hành và thư viện Python mà module yêu cầu. Cài collection không bảo đảm tự cài đủ các phụ thuộc ngoài Ansible.

Mặc định, collection cài thủ công qua `ansible-galaxy` thường nằm trong `~/.ansible/collections/ansible_collections/`, trừ khi đã cấu hình đường dẫn khác. Khi chuyển sang container hoặc execution environment, phải bảo đảm collection thực sự hiện diện trong **môi trường đang chạy job**, thay vì chỉ tồn tại trên laptop.

### Tại sao nên dùng FQCN?

Hai collection có thể cùng định nghĩa plugin tên `copy` hoặc `config`. Nếu chỉ viết tên ngắn, kết quả phụ thuộc quy tắc tìm kiếm plugin và bối cảnh của playbook/role. Viết `ansible.builtin.copy` hoặc `community.general.ini_file` giúp người đọc biết chính xác nội dung đến từ đâu và giảm nhầm lẫn khi bổ sung collection.

Từ khóa `collections:` trong playbook chỉ thiết lập phạm vi tìm kiếm cho một số tên ngắn; **nó không cài collection**. Vì vậy, khai báo `collections: [community.general]` mà chưa cài `community.general` vẫn có thể gặp lỗi không tìm thấy module.

## 5. Thử nghiệm: so sánh lõi và collection bổ sung

Nên thực hiện trên một **môi trường Python ảo** riêng. Ví dụ trên Linux/macOS:

```bash
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install ansible-core

ansible --version
python3 -m pip show ansible-core
ansible-doc -t module ansible.builtin.copy
```

`ansible --version` sẽ in phiên bản **ansible-core** hiện chạy. Bạn có thể quan sát đường dẫn Python và nơi Ansible tra cứu collection trong phần thông tin phiên bản.

Tạo file `site.yml`:

```yaml
---
- name: Thuc hanh module tu core va collection
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Ghi dau hieu bang module cua core
      ansible.builtin.copy:
        dest: /tmp/ansible-overview.txt
        content: "created_by=ansible\n"
        mode: "0644"

    - name: Ghi cau hinh INI bang community.general
      community.general.ini_file:
        path: /tmp/ansible-overview.ini
        section: app
        option: mode
        value: demo
        mode: "0644"
```

Với môi trường mới chỉ có `ansible-core`, task `ansible.builtin.copy` được cung cấp sẵn; task `community.general.ini_file` đòi hỏi collection `community.general`. Cài collection rồi chạy:

```bash
ansible-galaxy collection install community.general

# Xem truoc thay doi, neu module ho tro check/diff:
ansible-playbook -i localhost, site.yml --check --diff

# Ap dung tren may dang thuc hanh:
ansible-playbook -i localhost, site.yml
```

Thí nghiệm chỉ tác động tới hai tệp dưới `/tmp` trên máy chạy lệnh. Lần chạy thực đầu tiên thường báo thay đổi do tạo tệp; lần chạy sau lý tưởng báo trạng thái không đổi nếu nội dung đã khớp. Đây là cách quan sát **tính hội tụ/idempotency** của những module trên.

Nếu thay `python3 -m pip install ansible-core` bằng `python3 -m pip install ansible` trong một môi trường ảo **mới**, bộ collection do gói cộng đồng phát hành có thể đã bao gồm `community.general`. Hãy kiểm tra bằng `ansible-galaxy collection list` thay vì mặc định suy đoán mọi phiên bản đều có cùng tập collection.

Để xem rõ các gói Python nào được cài trong môi trường hiện tại:

```bash
python3 -m pip show ansible ansible-core
ansible --version
ansible-galaxy collection list
```

Việc không thấy gói Python `ansible` khi đã cài `ansible-core` là hoàn toàn bình thường. Ngược lại, một collection có thể tồn tại ngoài môi trường `pip` (ví dụ thư mục người dùng), nên phải kiểm tra **cả gói Python lẫn đường dẫn collection** khi xử lý lỗi.

## 6. Ansible Automation Platform: quản trị việc chạy automation

Khi một cá nhân chạy `ansible-playbook` trên máy của mình, thông tin xác thực, môi trường Python và nhật ký thường gắn với máy đó. Trong tổ chức, cần thống nhất ai được chạy, chạy trên inventory nào, theo lịch gì, với phiên bản nội dung và thư viện nào, và ai có thể xem kết quả.

**Red Hat Ansible Automation Platform (AAP)** đáp ứng nhu cầu vận hành đó. Theo cách phân nhóm trong tài liệu AAP 2.6, các chức năng chính gồm:

| Khả năng | Thành phần / khái niệm trong AAP | Giá trị |
| --- | --- | --- |
| Điều phối chạy playbook | **Automation controller** (Automation Execution) | Project, inventory, credential, job template, workflow, phân quyền, lịch chạy và lịch sử job |
| Phân phối nội dung | **Automation hub** (Automation Content) | Lưu trữ/chia sẻ collection và hình ảnh execution environment theo chính sách tổ chức |
| Phản ứng theo sự kiện | **Event-Driven Ansible controller** (Automation Decisions) | Rulebook theo dõi event và kích hoạt hành động khi thỏa điều kiện |
| Chạy nhất quán | **Automation execution environment (EE)** | Container image chứa runtime, collection và các phụ thuộc cần thiết |
| Phân phối tải ở nhiều vị trí | **Automation mesh** | Kết nối và định tuyến công việc đến các execution node phù hợp |

Trong một chu trình điển hình:

1. Nhóm kỹ thuật lưu playbook, role và `requirements.yml` trong Git.
2. Nhóm nền tảng xây dựng **execution environment** với phiên bản `ansible-core`, collection và dependency đã được kiểm thử.
3. Automation controller lấy nội dung dự án, sử dụng inventory và credential được cấp quyền, rồi chạy job trong EE tương ứng.
4. Người có quyền kiểm tra kết quả, nhật ký và lịch sử chạy; rulebook có thể kích hoạt workflow khi sự kiện phù hợp xuất hiện.

**AAP không thay thế cú pháp playbook hay khái niệm collection.** Playbook được viết theo Ansible vẫn là nội dung được chạy; AAP bổ sung các cơ chế tổ chức, kiểm soát và mở rộng. Một job chạy thành công trên laptop vẫn có thể thất bại trong AAP nếu EE thiếu collection/thư viện, tài khoản chạy thiếu quyền, inventory không đúng hoặc thiết lập kết nối khác.

### AAP, AWX, Galaxy và Automation Hub có giống nhau?

- **AWX** là dự án nguồn mở ở thượng nguồn của công nghệ automation controller. Không nên mặc định AWX có cùng phạm vi sản phẩm, quy trình phát hành hay cam kết hỗ trợ như AAP thương mại.
- **Ansible Galaxy** là hệ sinh thái/dịch vụ cộng đồng để khám phá và phân phối role, collection.
- **Automation Hub** là thành phần phục vụ phân phối nội dung trong AAP, có thể phục vụ các quy trình nội dung được tổ chức quản lý và tuyển chọn.
- **Collection community** và **collection có chứng nhận/hỗ trợ của nhà cung cấp** khác nhau về nguồn bảo trì, mức kiểm thử và chính sách hỗ trợ. Cài AAP không có nghĩa mọi collection bất kỳ trên Galaxy đều được Red Hat bảo đảm hỗ trợ.

AAP là sản phẩm thương mại gắn với điều khoản và quyền hỗ trợ theo gói sử dụng; `ansible-core` và gói Ansible cộng đồng có thể dùng độc lập cho tự động hóa nguồn mở. Chọn nền tảng dựa trên yêu cầu quản trị thực tế, không chỉ dựa vào số lượng máy.

## 7. Chọn công cụ cho từng tình huống

| Tình huống | Lựa chọn khởi đầu hợp lý | Lý do |
| --- | --- | --- |
| Học inventory, SSH, playbook, biến, template và các module nền tảng | `ansible-core` | Phạm vi nhỏ, thấy rõ những gì lõi cung cấp |
| Muốn có nhiều module cho nhiều loại hạ tầng ngay lúc thử nghiệm | Gói `ansible` | Có sẵn bộ collection cộng đồng được tuyển chọn |
| Tự động hóa một công nghệ cụ thể (Linux POSIX, thiết bị mạng, cloud...) | `ansible-core` + collection cần dùng | Chủ động phạm vi và phiên bản phụ thuộc |
| Chạy CI/CD hoặc nhiều dự án cần kết quả lặp lại | Khóa phiên bản core/collection và chuẩn hóa EE | Hạn chế sai khác giữa máy phát triển và nơi chạy |
| Nhiều đội cần phân quyền, lịch chạy, quy trình phê duyệt, báo cáo và quản trị tập trung | Đánh giá AAP theo nhu cầu tổ chức | Có các cơ chế điều phối, phân phối nội dung và quản trị ở mức nền tảng |

**Hai nguyên tắc khi vận hành nhiều máy:**

1. Tách **nội dung** (playbook, role, collection) khỏi **môi trường chạy** (core, Python, dependency và EE). Hai thứ cùng quyết định kết quả.
2. Kiểm soát phiên bản và đánh giá thay đổi. `--check`/`--diff` giúp quan sát trước ở những module hỗ trợ, nhưng không chứng minh rằng mọi module hay hệ thống ngoài Ansible đều được mô phỏng đầy đủ.

## 8. Những hiểu nhầm thường gặp và cách chẩn đoán

| Nhận định hoặc lỗi | Cách hiểu và xử lý |
| --- | --- |
| “Chưa cài gói `ansible` thì không chạy được playbook.” | Sai; `ansible-core` cung cấp CLI và đủ khả năng chạy playbook dùng nội dung tích hợp. |
| “`ansible.builtin` phải cài từ Galaxy.” | Sai; đây là collection tổng hợp của lõi. |
| “Có `collections: [community.general]` trong playbook là đủ.” | Sai; khai báo đó không cài nội dung. Dùng `ansible-galaxy collection install` hoặc tích hợp collection vào EE. |
| “Cài `ansible` là có toàn bộ module từ Galaxy.” | Sai; chỉ có tập collection được chọn trong bản phát hành cộng đồng, và những phụ thuộc ngoài collection vẫn có thể cần cài riêng. |
| “Phiên bản Ansible 15 đồng nghĩa core 15.” | Sai; mỗi gói có cách đánh số riêng. Tra bảng tương thích và kiểm tra runtime thực tế. |
| “Playbook chạy trên laptop nên đương nhiên chạy trong AAP.” | Sai; kiểm tra EE, collection, Python, credential, inventory, quyền và kết nối. |
| “Dùng AAP thì mọi nội dung tự động hóa đều được hỗ trợ.” | Sai; phạm vi hỗ trợ tùy sản phẩm, phiên bản, nguồn nội dung và điều khoản của nhà cung cấp. |

Khi nhận lỗi `couldn't resolve module/action 'community.general.ini_file'`, hãy kiểm tra theo thứ tự: FQCN viết đúng chưa; collection đã được cài trong đúng môi trường chạy chưa; đường dẫn collection có được Ansible tìm kiếm không; phiên bản core có tương thích với collection không. Sử dụng `ansible-doc` và `ansible-galaxy collection list` từ **cùng môi trường** với lệnh thực thi job để tránh chẩn đoán nhầm.

## 9. Câu hỏi tự kiểm tra

1. Một playbook chỉ có `ansible.builtin.copy` và `ansible.builtin.template` cần tối thiểu gói nào?  
   **Đáp án:** `ansible-core` cùng các điều kiện chạy cơ bản phù hợp.
2. Vì sao bạn có thể cài `ansible-core` rồi vẫn dùng được `community.general.ini_file`?  
   **Đáp án:** vì `community.general` là collection riêng có thể cài bổ sung và được runtime nạp khi cần.
3. Hai nhân viên chạy cùng repository nhưng nhận kết quả khác nhau. Ngoài inventory, cần kiểm tra những gì?  
   **Đáp án:** phiên bản `ansible-core`, collection, Python/thư viện liên quan, cấu hình Ansible, credential và môi trường thực thi.
4. Tổ chức muốn cấp quyền để nhiều nhóm chạy playbook theo lịch và lưu vết tập trung. Họ nên nghiên cứu thành phần nào?  
   **Đáp án:** các khả năng của Ansible Automation Platform, nhất là automation controller và execution environments.

## Tài liệu chính thức để đối chiếu

- [Installing Ansible — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html): hai gói `ansible-core` và `ansible`.
- [Releases and maintenance — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html): vòng đời và bảng tương thích phiên bản.
- [Using collections in a playbook](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_using_playbooks.html): FQCN và phạm vi tìm kiếm collection.
- [Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): Galaxy, `requirements.yml` và đường dẫn cài đặt.
- [Ansible components — Red Hat Ansible Automation Platform 2.6](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/discover-ansible_components): automation execution, content, decisions và mesh.
- [Define, create, and build execution environments — AAP 2.6](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/administer-define__create__and_build_execution_environments): vai trò của môi trường thực thi dạng container.
