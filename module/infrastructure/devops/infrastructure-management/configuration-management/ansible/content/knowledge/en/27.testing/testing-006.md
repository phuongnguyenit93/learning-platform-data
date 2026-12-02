# Tạo Molecule scenario cho role hoặc collection trong Ansible

Một role Ansible có thể chạy thành công lần đầu nhưng lỗi khi chạy lại, chỉ đúng trên máy của tác giả hoặc thiếu bước kiểm tra trạng thái sau triển khai. Ví dụ, role cài Nginx có thể tạo được tệp cấu hình nhưng quên bật dịch vụ; role tạo user có thể báo `changed` ở mọi lần chạy dù dữ liệu không đổi. Khi dùng role chung cho nhiều inventory, hệ điều hành và pipeline, những lỗi này dễ lan rộng.

**Molecule** giúp xây dựng môi trường thử nghiệm và tổ chức các bước **tạo môi trường → cấu hình bằng Ansible → xác minh kết quả → dọn dẹp** thành một *scenario* có thể chạy lặp lại. Đây là một phần quan trọng của chương **Kiểm thử** trong mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`: sau khi biết tổ chức roles/collections, quản lý inventory, playbook, biến Jinja2 và Ansible Vault, chúng ta cần chứng minh thay đổi có hiệu lực và nhất quán trước khi triển khai nhiều máy.

Sau bài này, bạn có thể:

- Hiểu vai trò của Molecule và phân biệt scenario với role, collection, driver, provisioner, verifier.
- Tạo cấu trúc `molecule/<scenario>/` và biết ý nghĩa các tệp `molecule.yml`, `converge.yml`, `verify.yml`, `prepare.yml`, `cleanup.yml`.
- Viết một scenario thực hành trên `localhost` để kiểm tra **convergence**, **idempotency** và trạng thái tệp sau khi role chạy.
- Gắn role trong Ansible collection vào scenario bằng tên đầy đủ (*fully qualified collection name*, FQCN).
- Chọn môi trường thử nghiệm phù hợp cho các role phụ thuộc systemd, package manager, Docker, cloud hoặc thiết bị mạng.
- Thiết kế kiểm thử trong CI, phân loại lỗi, bảo vệ bí mật và ngăn scenario tác động lên production.

## 1. Molecule kiểm thử điều gì?

Molecule là công cụ điều phối kiểm thử **Ansible roles**, và có thể dùng trong các dự án collection. Một scenario là tập hợp cấu hình và playbook mô tả **đối tượng thử**, **cách chuẩn bị**, **cách chạy role** và **điều kiện đạt**.

```mermaid
flowchart TD
    A["Mã role / collection"] --> B["Molecule scenario"]
    B --> C["Chuẩn bị instance hoặc môi trường test"]
    C --> D["Converge: chạy role"]
    D --> E["Idempotence: chạy lại role"]
    E --> F["Verify: kiểm tra trạng thái thực tế"]
    F --> G{"Đạt tất cả tiêu chí?"}
    G -->|Có| H["Cleanup / destroy"]
    G -->|Không| I["Giữ log, điều tra lỗi"]
    I --> H
```

Ba khái niệm thường bị nhầm:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Convergence** | Role chạy và đưa hệ thống tới trạng thái mong muốn, không có lỗi ngoài dự kiến. | Tệp `/etc/nginx/nginx.conf` được tạo. |
| **Idempotency** | Chạy lại role với cùng đầu vào và môi trường không tạo thay đổi không cần thiết. | Lần hai không sửa cùng tệp nếu nội dung giữ nguyên. |
| **Verification** | Có kiểm tra **kết quả thực tế** theo hợp đồng của role, chứ không chỉ nhìn exit code. | Tệp đúng nội dung, quyền và dịch vụ hoạt động. |

Convergence không tự chứng minh verification: task `template` có thể thành công nhưng đường dẫn hoặc cấu hình ứng dụng không đúng. Idempotency cũng không tự chứng minh tính đúng: một role không làm gì luôn có thể báo không thay đổi nhưng chẳng tạo ra cấu hình cần thiết.

Molecule không thay thế toàn bộ kiểm thử hệ thống. Nó hữu ích cho role/component test, còn kiểm thử liên thông giữa hàng trăm node, SLO, failover, bảo mật end-to-end và hiệu năng cần quy trình bổ sung.

## 2. Các thành phần của một scenario

Tùy phiên bản Molecule và plugin được cài, nội dung cấu hình có thể khác nhau. Các thành phần cần nhận biết:

| Thành phần | Trách nhiệm |
| --- | --- |
| `molecule.yml` | Khai báo scenario, driver, platform, provisioner, verifier và thứ tự hành động. |
| **Driver** | Phối hợp việc tạo/huỷ môi trường thử hoặc sử dụng hạ tầng do nhóm quản lý. Có thể là default/delegated hoặc plugin Docker, Podman, Vagrant, cloud tùy cài đặt. |
| **Platform** | Một hay nhiều instance/host cần kiểm thử, ví dụ `test-ubuntu` hoặc `localhost`. |
| **Provisioner** | Thực thi playbook đưa hệ thống về trạng thái mong muốn; thường là Ansible. |
| **Verifier** | Kiểm chứng kết quả, ví dụ `ansible.builtin.assert`, `stat`, `uri` trong playbook verify. |
| `create.yml` / `destroy.yml` | Tạo và huỷ tài nguyên nếu scenario tự quản lý instance bằng playbook hoặc provider tương ứng. |
| `prepare.yml` | Chuẩn bị điều kiện thử mà role **không có trách nhiệm tạo**, như fixture, repository giả, test user. |
| `converge.yml` | Gọi role hoặc những task chính cần kiểm thử. |
| `verify.yml` | Kiểm tra hậu điều kiện: file/service/API, permission, nội dung, trạng thái hệ thống. |
| `cleanup.yml` | Thu dọn trạng thái hoặc dữ liệu thử; không dùng để che lỗi role. |
| `side_effect.yml` | Mô phỏng sự kiện hoặc sự thay đổi ngoại sinh để kiểm tra resilience khi scenario cần. |

Một scenario **không nhất thiết phải có mọi tệp** trên. Với container driver, việc tạo instance thường do plugin quản lý; với môi trường có sẵn, nhóm vận hành có thể tự điều phối create/destroy. Phần nào có thể bỏ qua phụ thuộc vào driver và `test_sequence`.

### Những lệnh Molecule thường dùng

```bash
# Chạy toàn bộ chuỗi kiểm thử của scenario mặc định
molecule test

# Chỉ định scenario bằng tên
molecule test -s default

# Chạy playbook converge
molecule converge -s default

# Chạy bước xác minh, thường sau converge
molecule verify -s default

# Kiểm tra idempotence theo cách Molecule hỗ trợ
molecule idempotence -s default

# Xem các scenario/instance mà Molecule nhận diện
molecule list
```

`molecule test` chọn chuỗi hành động được khai báo cho scenario; việc bật/tắt bước `lint`, `create`, `destroy`, `idempotence` hay `verify` còn phụ thuộc cấu hình và phiên bản. Đừng chỉ chạy `converge` rồi kết luận role đã được kiểm thử đầy đủ.

## 3. Chuẩn bị môi trường kiểm thử

Trên controller, cần có Python, `ansible-core`, Molecule và các collections/plugins mà role sử dụng. Có thể tạo môi trường Python riêng cho dự án, rồi cài phiên bản đã được kiểm thử trong file dependency của nhóm.

Ví dụ trên shell Unix:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ansible-core molecule ansible-lint
ansible --version
molecule --version
```

Trong PowerShell, cú pháp kích hoạt virtual environment khác; nếu triển khai Molecule trên Windows controller, cần kiểm tra tính tương thích của Ansible/Molecule và plugin với môi trường chạy thực tế. Linux hoặc môi trường CI Linux thường thuận tiện hơn.

Nếu role dùng collection bên ngoài `ansible.builtin`:

```bash
ansible-galaxy collection install -r collections/requirements.yml
```

File `collections/requirements.yml` cần được dự án chuẩn bị với tên và phiên bản collection phù hợp. Không mặc định rằng chỉ cài `molecule` là đã cài Docker driver, tất cả collections hay các chương trình quản lý VM.

**Bài thực hành chính dưới đây dùng local driver**, không cần Docker hoặc quyền tạo VM, đồng thời chỉ ghi vào một thư mục thử nghiệm. Nó minh họa cấu trúc và tư duy kiểm thử. Với role quản lý service thật, bạn sẽ thay platform bằng container/VM phù hợp ở phần sau.

## 4. Xây dựng một role mẫu có thể kiểm thử trên localhost

Ta tạo role `demo_marker`: nhận đường dẫn và nội dung cấu hình, sau đó dùng `ansible.builtin.copy` để tạo tệp. Role đơn giản nhưng đủ minh họa convergence, quyền file và idempotency.

### 4.1. Cấu trúc thư mục

```text
roles/
└── demo_marker/
    ├── defaults/
    │   └── main.yml
    ├── tasks/
    │   └── main.yml
    └── molecule/
        └── default/
            ├── molecule.yml
            ├── converge.yml
            ├── verify.yml
            └── cleanup.yml
```

Thư mục `roles/demo_marker` là **gốc role**; chạy Molecule tại đây hoặc cấu hình đường dẫn dự án theo cách mà phiên bản Molecule đang sử dụng. Không tạo tệp nội dung thật của role bằng tay trong project production để làm lab; đây là một dự án học riêng.

**`defaults/main.yml`**

```yaml
---
demo_marker_path: /etc/demo-marker.conf
demo_marker_message: managed-by-ansible
```

Hai biến này tạo thành đầu vào công khai của role. Giá trị mặc định `/etc/demo-marker.conf` là **đường dẫn production giả định**; scenario sẽ ghi đè sang thư mục riêng để không cần quyền root và không tác động đến cấu hình hệ thống.

**`tasks/main.yml`**

```yaml
---
- name: Viết marker theo cấu hình mong muốn
  ansible.builtin.copy:
    dest: "{{ demo_marker_path }}"
    content: "{{ demo_marker_message }}\n"
    mode: "0644"
```

`copy` với `content` cố gắng đồng bộ nội dung đã khai báo. Khi tệp đã có đúng nội dung và thuộc tính, lần chạy tiếp theo thường không phát sinh `changed`. Đây là hành vi thuận lợi để kiểm thử idempotency.

**Giới hạn chủ đề:** đây là role demo về quản lý một tệp; nó không tự kiểm tra nội dung đầu vào. Với role production, còn cần xét quyền truy cập, owner/group, khả năng ghi vào đường dẫn, dữ liệu nhạy cảm và tác động lên ứng dụng.

## 5. Tạo scenario `default` cho role

### 5.1. Cấu hình `molecule/default/molecule.yml`

```yaml
---
driver:
  name: default

platforms:
  - name: local-sandbox
    ansible_connection: local

provisioner:
  name: ansible

verifier:
  name: ansible

scenario:
  test_sequence:
    - dependency
    - syntax
    - converge
    - idempotence
    - verify
    - cleanup
```

Ý tưởng của scenario:

- **`default` driver:** dùng môi trường đã có, ở đây là controller qua local connection; không yêu cầu Molecule tự tạo/hủy VM.
- **Một platform tên `local-sandbox`:** Ansible chỉ thực thi trên máy local.
- **`ansible` provisioner/verifier:** cùng dùng playbook Ansible để thực thi và kiểm chứng.
- **`test_sequence`:** chỉ chạy các hành động cần cho bài lab. Không có `create` hoặc `destroy` vì không có hạ tầng để provision/hủy; thay vào đó `cleanup` xóa dữ liệu thử.

Tên và cách sử dụng driver mặc định, cú pháp cấu hình platform có thể thay đổi theo phiên bản Molecule/plugin. Hãy cố định bộ phiên bản trong dự án và kiểm tra tài liệu driver tương ứng nếu môi trường đang dùng không hỗ trợ cấu hình local này. Nếu muốn dùng Docker hoặc VM, phải chọn driver, collection và lifecycle phù hợp thay vì sao chép nguyên cấu hình trên.

### 5.2. Viết `molecule/default/converge.yml`

```yaml
---
- name: Áp dụng role lên môi trường thử độc lập
  hosts: all
  connection: local
  gather_facts: false

  pre_tasks:
    - name: Tạo thư mục chứa artifact của scenario
      ansible.builtin.file:
        path: "{{ playbook_dir }}/.work"
        state: directory
        mode: "0700"

  roles:
    - role: demo_marker
      vars:
        demo_marker_path: "{{ playbook_dir }}/.work/marker.txt"
        demo_marker_message: molecule-lab
```

`playbook_dir` là thư mục chứa `converge.yml`, vì vậy file test nằm trong `molecule/default/.work/marker.txt`, không phải `/etc/demo-marker.conf`. `connection: local` giữ thao tác trên controller. Task chuẩn bị thư mục vẫn có thể là `pre_tasks` vì role chỉ chịu trách nhiệm viết file, không chịu trách nhiệm tạo toàn bộ thư mục thử nghiệm.

Vai trò Molecule ở đây là gọi role **qua API biến giống khi dùng thực tế**. Đừng kiểm thử bằng cách sao chép nguyên logic role vào `converge.yml`: nếu mã role thay đổi, bài test sao chép có thể vẫn xanh nhưng không kiểm tra mã thật.

### 5.3. Viết `molecule/default/verify.yml`

```yaml
---
- name: Xác minh hậu điều kiện sau converge
  hosts: all
  connection: local
  gather_facts: false

  tasks:
    - name: Đọc trạng thái file marker
      ansible.builtin.stat:
        path: "{{ playbook_dir }}/.work/marker.txt"
      register: marker_file

    - name: Bảo đảm file tồn tại và có quyền phù hợp
      ansible.builtin.assert:
        that:
          - marker_file.stat.exists
          - marker_file.stat.isreg
          - marker_file.stat.mode == "0644"
        fail_msg: "Role chưa tạo file marker đúng quyền."

    - name: Đọc nội dung file marker
      ansible.builtin.slurp:
        src: "{{ playbook_dir }}/.work/marker.txt"
      register: marker_raw

    - name: So sánh nội dung theo hợp đồng của role
      ansible.builtin.assert:
        that:
          - (marker_raw.content | b64decode | trim) == "molecule-lab"
        fail_msg: "Nội dung marker không đúng cấu hình mong muốn."
```

Các `assert` kiểm tra **kết quả trên hệ thống**. `stat` kiểm tra file thường và mode; `slurp` đọc nội dung (được biểu diễn base64 trong dữ liệu trả về), rồi `b64decode` giải mã để so sánh. Dùng `trim` trong bài demo vì chỉ cần xác nhận giá trị text, bỏ qua ký tự xuống dòng cuối file.

Với tệp chứa secret thật, **không** dùng `debug` hoặc hiển thị `slurp` ra log; việc đọc bản rõ cũng cần hạn chế. Các bài test bí mật nên kiểm tra tính đúng bằng cách không lộ giá trị, với `no_log: true` khi phù hợp.

### 5.4. Viết `molecule/default/cleanup.yml`

```yaml
---
- name: Xóa artifact riêng của scenario
  hosts: all
  connection: local
  gather_facts: false
  tasks:
    - name: Xóa thư mục thử nghiệm
      ansible.builtin.file:
        path: "{{ playbook_dir }}/.work"
        state: absent
```

`cleanup` chỉ xóa **thư mục do scenario tự tạo**, không xóa file hệ thống, VM hoặc dữ liệu người dùng khác. Ở đây đường dẫn cố định theo `playbook_dir`; không dùng một biến đường dẫn tùy ý thiếu kiểm chứng cho thao tác `state: absent`.

Trong test CI, vẫn cần xem lại quyền ghi của worker, file `.work` có thể bị các công cụ backup/indexing đọc, và hai phiên test chạy cùng scenario trên cùng thư mục sẽ đụng nhau. Mỗi job nên có workspace độc lập.

## 6. Chạy và diễn giải kết quả

Chuyển tới thư mục gốc của role `roles/demo_marker` và chạy:

```bash
# Kiểm tra Molecule có nhận diện scenario
molecule list

# Chạy đầy đủ test sequence
molecule test -s default
```

Nếu cần quan sát từng bước khi sửa bài:

```bash
# Kiểm tra cú pháp và thực thi converge
molecule syntax -s default
molecule converge -s default

# Kiểm tra role chạy lại có idempotent không
molecule idempotence -s default

# Kiểm tra trạng thái bằng verify.yml
molecule verify -s default

# Thu dọn artifact bài thử
molecule cleanup -s default
```

Các lệnh chạy từng bước phải theo thứ tự hợp lý: `verify` sẽ thất bại nếu `converge` chưa tạo file; `cleanup` xóa dữ liệu kiểm tra. Việc điều phối chi tiết và tên hành động được hỗ trợ cần đối chiếu với phiên bản Molecule đang cài.

### Kết quả mong đợi

| Bước | Quan sát dự kiến | Ý nghĩa |
| --- | --- | --- |
| `syntax` | Playbook đọc được, không báo lỗi cú pháp | Chưa chứng minh role đúng về nghiệp vụ. |
| `converge` lần đầu | Task tạo thư mục/file có thể báo `changed` | Tạo trạng thái mong muốn trên môi trường thử. |
| `idempotence` | Lần chạy kế tiếp không báo thay đổi ngoài dự kiến | Role ổn định với cùng dữ liệu đầu vào. |
| `verify` | Các assert tồn tại, mode, nội dung đều đạt | Trạng thái thực tế đáp ứng hợp đồng đã viết. |
| `cleanup` | `.work` được xóa | Không để lại artifact bài thử trong workspace. |

Molecule sử dụng kết quả `changed` của Ansible để đánh giá idempotence. Một task có `changed_when: false` cố định có thể khiến lần hai trông “xanh” mà thực tế vẫn đang thay đổi hệ thống. Vì vậy không được dùng `changed_when: false` như cách che một role không idempotent; hãy sửa điều kiện hoặc module gây thay đổi.

Ngược lại, có những tác vụ **chủ đích không idempotent**, như xoay secret theo lần chạy, tạo timestamp hoặc restart dịch vụ bắt buộc. Khi đó cần thiết kế lại hợp đồng kiểm thử, tách tác vụ ra scenario riêng hoặc xác định rõ lý do ngoại lệ; không xóa bỏ hoàn toàn bước kiểm thử idempotence mà không có giải thích.

### Nếu scenario không tìm thấy role

Một lỗi thường gặp là Molecule chạy được nhưng Ansible báo không tìm thấy `demo_marker`. Hãy xác minh project được đặt trong bố cục role chuẩn và được chạy từ **thư mục gốc role**, đồng thời kiểm tra role search path, `ansible.cfg` và tên role thực tế. Với collection, sử dụng FQCN; tránh giải quyết bằng cách copy mã role vào playbook test.

## 7. Tạo scenario cho role nằm trong collection

Khi sử dụng Ansible Galaxy collections, role có thể được tham chiếu bằng FQCN `namespace.collection.role`, ví dụ `acme.platform.demo_marker`. Collection có thể chứa nhiều role, plugin và module; một scenario phải nói rõ **thành phần nào đang được kiểm thử**.

Ví dụ bố cục collection:

```text
ansible_collections/
└── acme/
    └── platform/
        ├── galaxy.yml
        ├── roles/
        │   └── demo_marker/
        │       ├── defaults/main.yml
        │       └── tasks/main.yml
        └── extensions/
            └── molecule/
                └── default/
                    ├── molecule.yml
                    ├── converge.yml
                    ├── verify.yml
                    └── cleanup.yml
```

Một số phiên bản/cách tích hợp cũng tổ chức scenario dưới `roles/<role>/molecule/`. Vị trí Molecule tự tìm kiếm scenario trong **collection root** và hỗ trợ đường dẫn `extensions/molecule` cần kiểm tra theo phiên bản công cụ. Trong pipeline, hãy cố định cấu trúc đó và chạy Molecule đúng working directory; đừng dựa vào đường dẫn tình cờ được IDE tạo.

Đối với collection-level scenario, ví dụ `converge.yml`:

```yaml
---
- name: Converge role trong collection
  hosts: all
  connection: local
  gather_facts: false

  pre_tasks:
    - name: Chuẩn bị thư mục thử
      ansible.builtin.file:
        path: "{{ playbook_dir }}/.work"
        state: directory
        mode: "0700"

  tasks:
    - name: Chạy role theo FQCN
      ansible.builtin.include_role:
        name: acme.platform.demo_marker
      vars:
        demo_marker_path: "{{ playbook_dir }}/.work/marker.txt"
        demo_marker_message: molecule-lab
```

Phần `molecule.yml`, `verify.yml` và `cleanup.yml` dùng tư tưởng tương tự role standalone. Sự khác biệt là **cách Ansible định vị role**: phải có collection `acme.platform` trong đường dẫn `ANSIBLE_COLLECTIONS_PATH` hoặc môi trường cài đặt phù hợp, đúng cấu trúc `ansible_collections/acme/platform`, và dùng FQCN.

Trong CI có thể chạy Molecule ở working directory của collection theo cách phiên bản đang hỗ trợ, hoặc chạy scenario dưới chính role. Điều quan trọng là test phải nạp **mã của collection tại commit đang kiểm thử**, không vô tình lấy một phiên bản cũ cùng tên đã cài toàn cục trên controller.

### Chọn phạm vi scenario trong collection

| Đối tượng trong collection | Scenario nên tập trung vào | Ví dụ xác minh |
| --- | --- | --- |
| Role `web` | Đầu vào role và trạng thái hệ thống sau converge | Nginx chạy, config đúng, idempotent |
| Role `database` | Package, file, service, permission và phụ thuộc | Service active, DB config đúng |
| Role `firewall` | Rule và các luồng mạng được phép/chặn | Tài nguyên rule đúng, quản trị không bị chặn |
| Module/plugin riêng | Dữ liệu vào/ra và tương tác API | Unit/integration test chuyên biệt ngoài Molecule khi phù hợp |
| Nhiều role phối hợp | Tương tác giữa roles trên cùng môi trường | Dịch vụ A kết nối thành công tới B |

Molecule rất hữu ích cho role và luồng cấu hình. **Không bắt buộc mọi plugin trong collection phải được kiểm thử bằng Molecule**: action/filter/lookup/module tự viết có thể cần unit test, integration test hoặc framework chuyên biệt hơn để kiểm tra các hàm và API của chúng.

## 8. Từ scenario local sang Docker, VM và matrix hệ điều hành

Lab localhost kiểm tra cách dùng role và assertions, nhưng không chứng minh role cấu hình hệ điều hành thực trên Ubuntu, Debian, Rocky Linux hoặc Windows. Lựa chọn platform phải phù hợp với loại tài nguyên được quản lý.

| Nhu cầu | Môi trường thử gợi ý | Giới hạn |
| --- | --- | --- |
| Biến, template đơn giản, tạo file không cần root | Local/delegated | Không tái hiện package manager, systemd hay OS khác |
| Role chạy trên Linux user space và file system | Docker/Podman phù hợp | Container thường không có systemd hoặc hành vi kernel như VM |
| Role quản lý systemd, reboot, kernel/network | VM (Vagrant/cloud/driver tương ứng) | Tốn tài nguyên và cần kiểm soát lifecycle/chi phí |
| Role đa distro | Nhiều platform Ubuntu/Debian/Rocky/AlmaLinux | Mỗi OS/version cần image hoặc VM tương ứng đã kiểm chứng |
| Role quản lý switch/router | Lab mô phỏng hoặc thiết bị test riêng | Không chạy module `ios_config` trong container Linux bất kỳ |
| Role Windows | VM Windows + WinRM/PSRP phù hợp | Không thể kiểm chứng PowerShell/service Windows trong container Linux |

### Ví dụ cấu hình platform với Docker

Khi nhóm đã cài Molecule Docker driver tương thích và engine Docker, `molecule.yml` có thể có cấu trúc:

```yaml
---
driver:
  name: docker

platforms:
  - name: test-python
    image: python:3.12-slim
    pre_build_image: true

provisioner:
  name: ansible

verifier:
  name: ansible
```

Đây là **ví dụ minh họa cấu hình driver**, không thể chạy nếu chỉ cài Molecule lõi. Tùy phiên bản, driver Docker có thể nằm trong gói plugin riêng (ví dụ `molecule-plugins[docker]`) và cần connection plugin/collection Docker tương thích. Muốn kiểm thử role `demo_marker` trên container, cần đổi `converge.yml`/`verify.yml` bỏ `connection: local` và chọn đường dẫn bên trong instance; nếu để `connection: local`, role có thể vẫn thao tác trên controller và kiểm thử sai đối tượng.

Image `python:3.12-slim` phù hợp để minh họa thao tác file, nhưng **không phải môi trường thích hợp để kiểm tra systemd**. Role dùng `ansible.builtin.systemd_service` hoặc `service` cần môi trường thực sự có init/service manager, hoặc fixture được thiết kế để kiểm thử đúng hành vi cần xác nhận.

### Một role đa OS nên có scenario như thế nào?

Ví dụ role `time_sync` tuyên bố hỗ trợ Ubuntu 22.04/24.04, Debian 12 và Rocky Linux 9. Thay vì giả định một container Ubuntu đủ chứng minh khả năng hỗ trợ, nhóm có thể tạo:

- `molecule/ubuntu/`: xác minh package, config path, service name theo Ubuntu.
- `molecule/debian/`: kiểm tra đường dẫn, quyền và hành vi trên Debian.
- `molecule/rocky/`: kiểm tra tên dịch vụ và package trên Rocky Linux.
- `molecule/unsupported/`: xác minh role từ chối OS ngoài ma trận trước khi thay đổi.

Nếu nhiều scenario có logic verify chung, có thể tái sử dụng qua tệp playbook hoặc role test-helper rõ ràng, nhưng nên giữ tiêu chí đầu ra riêng cho từng nền tảng. Dùng cùng role và biến đầu vào, kiểm tra khác biệt hệ điều hành mà role **tuyên bố hỗ trợ**.

## 9. Thiết kế `verify.yml` theo hợp đồng, không theo chi tiết triển khai

Test tốt cần chứng minh **hành vi quan sát được**. Với role Nginx, các tiêu chí có thể gồm:

```yaml
---
- name: Verify Nginx trên instance Linux test
  hosts: all
  gather_facts: false
  tasks:
    - name: Kiểm tra tệp cấu hình đã được tạo
      ansible.builtin.stat:
        path: /etc/nginx/nginx.conf
      register: nginx_conf

    - name: Yêu cầu tệp tồn tại
      ansible.builtin.assert:
        that:
          - nginx_conf.stat.exists
          - nginx_conf.stat.isreg

    - name: Kiểm tra dịch vụ đáp ứng HTTP cục bộ
      ansible.builtin.uri:
        url: http://127.0.0.1/
        status_code: 200
        timeout: 5
      register: web_result
      retries: 10
      delay: 2
      until: web_result.status is defined and web_result.status == 200
```

Đoạn này giả định instance đã chạy Nginx và có HTTP listener trên cổng 80. Nếu role quản lý reverse proxy cổng 8080, HTTPS hoặc web root khác, hãy chỉnh hậu điều kiện theo **giao diện công khai của role**. Đừng kiểm tra cứng một private variable nội bộ không ảnh hưởng hành vi người dùng nếu đó không phải một phần hợp đồng được công bố.

### Những điều nên và không nên assert

| Nên xác minh | Vì sao | Không nên chỉ dựa vào |
| --- | --- | --- |
| Tệp tồn tại, nội dung/permission đúng | Phản ánh trạng thái cần đạt | Task `copy` đã trả exit code 0 |
| Dịch vụ phản hồi hoặc có health signal hợp lệ | Kiểm tra tác động thực | `systemctl start` đã được gọi |
| Chạy lại không phát sinh thay đổi | Đo idempotency | Gắn `changed_when: false` lên mọi task |
| Điều kiện sai bị từ chối sớm | Bảo vệ người vận hành | Cú pháp YAML hợp lệ |
| Quy trình rollback hoặc failure path khi cần | Kiểm chứng hậu quả khi lỗi | Chỉ test đường đi thành công |
| Output không phát tán secret | Giảm nguy cơ trong CI | Chỉ mã hóa biến nguồn bằng Vault |

Khi cần kiểm thử nhánh lỗi, nên có scenario riêng hoặc một bước `side_effect` được kiểm soát. Ví dụ tắt một dependency giả để kiểm tra role thông báo lỗi rõ ràng. Đừng gây lỗi lên máy dùng chung hoặc hệ thống production để kiểm tra `rescue`.

## 10. Xử lý test idempotence và sự khác biệt môi trường

Molecule idempotence thường chạy lại converge và kiểm tra có task nào báo thay đổi không. Nếu bị lỗi ở lần hai, hãy đọc log từng task và xác định **thay đổi nào là không mong muốn**.

### Ví dụ không idempotent

```yaml
- name: Thêm dòng cấu hình vào file mỗi lần chạy
  ansible.builtin.shell: |
    echo "managed=true" >> /tmp/app.conf
```

Task trên append thêm dòng mỗi lần chạy. Kể cả khi script luôn thành công, file bị lặp và không có `creates`/điều kiện trạng thái. Mẫu phù hợp hơn:

```yaml
- name: Bảo đảm file có nội dung đã biết
  ansible.builtin.copy:
    dest: /tmp/app.conf
    content: "managed=true\n"
    mode: "0644"
```

Hoặc dùng `lineinfile`, `template` hay module chuyên biệt nếu cần giữ những phần khác của file. Đừng đổi `changed_when` để báo `false` khi task vẫn đang chỉnh sửa hệ thống; cần sửa **hành vi** thay vì sửa báo cáo.

### Những nguyên nhân idempotence fail thường gặp

1. **Timestamp hoặc dữ liệu ngẫu nhiên** được render lại vào template mỗi lần.
2. **Lệnh `shell`/`command`** ghi file hoặc restart mà thiếu điều kiện.
3. **Handler được notify mỗi lần** do task cha luôn `changed`.
4. **Giá trị mặc định không ổn định**, ví dụ lấy phiên bản `latest` rồi repository thay đổi giữa hai lần.
5. **Sự khác biệt OS hoặc filesystem** khiến mode/owner hoặc đường dẫn bị chuẩn hóa khác.
6. **Dữ liệu môi trường bị thay đổi từ bên ngoài** giữa các bước test, ví dụ service tự viết lại config.

Không phải mọi task thay đổi theo thời gian đều là lỗi. Chẳng hạn role có nhiệm vụ bắt buộc refresh token mỗi lần thực thi là một loại hợp đồng khác. Hãy tách phần đó khỏi scenario idempotency của cấu hình ổn định và định nghĩa rõ tiêu chí riêng cho nó.

## 11. Tổ chức Molecule trong CI/CD

Khi role hoặc collection được đưa vào Git, Molecule phù hợp làm một trong các quality gates trước khi merge hoặc phát hành.

```mermaid
flowchart TD
    A["Commit / Pull request"] --> B["YAML syntax + ansible-lint"]
    B --> C["Molecule scenario local hoặc container"]
    C --> D["Converge + idempotence + verify"]
    D --> E{"Các scenario bắt buộc đều đạt?"}
    E -->|Không| F["Báo fail, sửa role"]
    E -->|Có| G["Review / merge"]
    G --> H["Kiểm thử VM, staging và rollout theo quy trình"]
```

Ví dụ các bước khái niệm trong job CI Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-test.txt
ansible-lint
molecule test -s default
```

`requirements-test.txt` là file dependency **do dự án quản lý** với versions `ansible-core`, Molecule, drivers, `ansible-lint` và thư viện cần thiết. Bài học không tạo file này; để chạy ví dụ CI thật, bạn cần lập danh sách dependency và pin phiên bản tương thích. Nếu collection/role có collection dependencies, cài chúng trước khi chạy scenario.

### Chiến lược test theo tốc độ và rủi ro

| Tầng kiểm thử | Chạy khi nào | Nội dung |
| --- | --- | --- |
| `yamllint`, `ansible-lint`, syntax | Mỗi commit/PR | Cấu trúc và những lỗi phổ biến |
| Molecule local | Mỗi PR | Biến, template, file, idempotence cơ bản |
| Molecule Docker | Mỗi PR hoặc nhánh tích hợp | Hành vi Linux user space tương thích |
| Molecule VM matrix | Trước release hoặc trên các PR ảnh hưởng OS | systemd, package manager, OS thực |
| Staging integration | Trước triển khai production | Quan hệ đa role/đa node, quyền, bí mật, mạng |
| Canary production | Theo quy trình phát hành được duyệt | Trạng thái thực và quan sát tác động trên hệ thống thật |

Với role đang phát triển, một scenario local tốt hơn không có test. Tuy nhiên, không nên suy diễn kết quả test local sang tuyên bố “hỗ trợ Ubuntu, Debian, Rocky và Windows”. Mỗi nền tảng phải có bằng chứng phù hợp.

### Cách bảo vệ môi trường thử

- **Không trỏ scenario vào inventory production** hoặc một host đang được dùng chung chỉ vì dễ kết nối.
- Dùng credentials chỉ có quyền trên tài nguyên test; tách bí mật dev/staging/prod.
- Nếu dùng Docker/cloud, chỉ cấp quyền tạo/hủy tài nguyên test cần thiết, giới hạn chi phí và có chính sách cleanup.
- Không in biến đã giải mã, Ansible Vault password hoặc private key vào log CI. Khi test role có secret, dùng dữ liệu giả và `no_log: true` đúng chỗ.
- Không để `destroy.yml` xóa host/cloud resource ngoài bộ được scenario tạo và ghi nhận.
- Mỗi pipeline dùng workspace/instance name riêng để các lần test đồng thời không làm ảnh hưởng nhau.

## 12. Debug các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| `molecule: command not found` | Chưa cài vào virtual environment hoặc shell dùng sai Python | Kích hoạt venv, kiểm tra `molecule --version`. |
| Không nhận thấy scenario | Sai working directory hoặc cấu trúc `molecule/<name>` | Kiểm tra gốc role/collection, `molecule list`. |
| Driver không được nhận diện | Chưa cài plugin driver hoặc phiên bản không tương thích | Kiểm tra gói Molecule/plugin và tài liệu phiên bản đang dùng. |
| Không tìm thấy role | Tên sai, `ANSIBLE_ROLES_PATH` thiếu hoặc collection không được nhận diện | Kiểm tra search path, FQCN và working directory. |
| Converge chạy trên controller thay vì container | Còn `connection: local` trong playbook dùng Docker driver | Xác định đúng `hosts`, connection và platform instance. |
| Converge thành công, verify fail | Hậu điều kiện khác kết quả thực tế | Kiểm tra file/service/API và giá trị mong đợi. |
| Idempotence fail | Task thay đổi mỗi lần chạy | Xem task `changed`, tránh timestamp/append/restart vô điều kiện. |
| `--check` pass nhưng chạy thật fail | Check mode không mô phỏng đầy đủ cài package hoặc service | Kiểm thử converge thực trên môi trường cô lập. |
| Test service systemd fail trong container | Image không có systemd/privileges phù hợp | Dùng VM/systemd-enabled environment đã kiểm chứng. |
| Verify không thấy file | Cleanup chạy sớm hoặc file nằm trên host khác | Kiểm tra thứ tự test và đích kết nối. |
| CI test đụng nhau | Cùng instance name, thư mục local hoặc tài nguyên cloud | Tạo workspace/namespace test riêng cho mỗi job. |
| Lệnh destroy gây lỗi hoặc có nguy cơ xóa nhầm | Driver/`destroy.yml` không giới hạn owner | Chỉ hủy resource do scenario tạo; kiểm tra identifier trước khi chạy. |

## 13. Bài tập củng cố

**Bài tập 1 — Phân biệt các bước.** Role tạo file thành công ở lần đầu nhưng lần hai luôn báo `changed`. `verify` vẫn đạt. Scenario có thể phát hiện điều gì?

> **Đáp án gợi ý:** Convergence/verification đạt, nhưng idempotence thất bại. Cần tìm task gây thay đổi không cần thiết, sửa bằng module khai báo trạng thái hoặc điều kiện phù hợp.

**Bài tập 2 — Chọn môi trường.** Role cài `chrony` và chạy `systemd_service` trên Ubuntu/Rocky. Một scenario dùng `python:3.12-slim` báo lỗi systemd. Có thể kết luận role sai?

> **Đáp án gợi ý:** Chưa. Container không có systemd có thể không đáp ứng hợp đồng môi trường của role. Cần thử trên VM hoặc image/runner có systemd thật và phiên bản OS được hỗ trợ.

**Bài tập 3 — Role trong collection.** Collection `acme.platform` có role `web`. Trong `converge.yml`, bạn nên dùng tên nào?

> **Đáp án gợi ý:** `acme.platform.web`, đồng thời bảo đảm collection ở đúng `ANSIBLE_COLLECTIONS_PATH` và test dùng mã của phiên bản đang phát triển.

**Bài tập 4 — Kiểm thử dữ liệu nhạy cảm.** Role render password đã được mã hóa bằng Vault vào file trên instance. Có nên `debug` biến password trong `verify.yml` để so sánh không?

> **Đáp án gợi ý:** Không. Dùng giá trị giả và phép xác minh không lộ secret, đồng thời bảo vệ file đích, log/artifact và dùng `no_log` khi cần. Vault chỉ bảo vệ bản lưu mã hóa, không che tự động output runtime.

**Bài tập 5 — Tiêu chí đầu ra.** `converge` role Nginx trả exit code 0. Vì sao vẫn cần `verify`?

> **Đáp án gợi ý:** Vì thành công của task chưa chứng minh endpoint trả đúng HTTP, config hoạt động hoặc service thực sự sẵn sàng. `verify` kiểm tra trạng thái quan sát được.

**Bài tập 6 — An toàn cleanup.** Một scenario delegated có `cleanup.yml` xóa đường dẫn lấy từ biến `test_dir`. Biến đó không được validate. Rủi ro là gì?

> **Đáp án gợi ý:** Nếu biến bị ghi đè thành thư mục ngoài phạm vi test, cleanup có thể xóa dữ liệu không mong muốn. Cần dùng đường dẫn fixture cố định, tạo workspace riêng và kiểm soát tên resource do scenario sở hữu.

**Bài tập 7 — Kiểm thử OS không hỗ trợ.** Role chỉ công bố hỗ trợ Ubuntu 24.04 và Debian 12. Cần thử những gì ngoài hai ca thành công?

> **Đáp án gợi ý:** Tình huống distro/version ngoài ma trận phải **fail sớm, rõ lý do và không làm thay đổi cấu hình**. Kiểm tra cả giả định quyền, systemd, repo package và các biến đầu vào.

## 14. Ghi nhớ khi tạo Molecule scenario

1. **Scenario là hợp đồng kiểm thử:** xác định môi trường, cách áp dụng role và hậu điều kiện phải đúng.
2. **Kiểm tra ba chiều:** role chạy thành công, chạy lại ổn định và trạng thái thực đáp ứng yêu cầu.
3. **Bắt đầu bằng môi trường cô lập nhỏ:** local dành cho kiểm thử file/template đơn giản; Docker/VM được chọn theo dịch vụ, OS và quyền cần thiết.
4. **Với collection, nạp đúng mã bằng FQCN:** tránh vô tình kiểm tra phiên bản cài toàn cục.
5. **Không dùng test để che lỗi thực thi:** idempotence cần sửa hành vi của task, verify cần đo kết quả, check mode không thay thế chạy thử.
6. **Đưa Molecule vào CI cùng lint/syntax và quản lý an toàn lifecycle:** đặc biệt khi scenario tạo VM/container, dùng secret hoặc có destroy step.

Tài liệu đọc thêm: [Molecule documentation](https://ansible.readthedocs.io/projects/molecule/), [Molecule configuration](https://ansible.readthedocs.io/projects/molecule/configuration/), [Molecule getting started](https://ansible.readthedocs.io/projects/molecule/getting-started/), [Ansible — Testing strategies](https://docs.ansible.com/ansible/latest/reference_appendices/test_strategies.html), [Ansible Lint](https://ansible.readthedocs.io/projects/lint/).
