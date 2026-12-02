# Tổ chức create, prepare, converge, verify và destroy theo scenario

Một playbook Ansible có thể chạy thành công nhưng vẫn tạo sai cấu hình, dùng nhầm biến, hoặc báo thay đổi ở mọi lần chạy. Để kiểm tra role và playbook một cách có hệ thống, cần **dựng môi trường thử nghiệm → chuẩn bị điều kiện → áp dụng cấu hình → xác minh kết quả → thu hồi tài nguyên**. Trong hệ sinh thái Ansible, **Molecule** tổ chức quy trình này bằng các **scenario** và những action như `create`, `prepare`, `converge`, `verify` và `destroy`.

Đây là bài thuộc chương **Kiểm thử** trong lộ trình làm chủ tự động hóa cấu hình hạ tầng bằng Ansible. Nội dung kết nối inventory, kết nối SSH, playbook, module, biến Jinja2, roles, collections, Vault và kiểm tra thay đổi trước khi vận hành nhất quán nhiều máy. Trọng tâm là xây dựng một scenario tự chứa có thể chạy lại trên máy phát triển và trong CI/CD, đồng thời hiểu giới hạn của từng bước kiểm thử.

> **Nguyên tắc:** Một scenario phải làm rõ ba điều: **môi trường nào đang được kiểm thử, mã Ansible nào đang được chạy và điều kiện nào chứng minh kết quả là đúng**. “Playbook chạy xong” chưa đủ để kết luận cấu hình đúng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích khái niệm **Molecule scenario** và tổ chức nhiều scenario cho một role.
- Phân biệt trách nhiệm của `create`, `prepare`, `converge`, `verify` và `destroy`.
- Tạo cấu trúc `molecule/default/` và viết các playbook tương ứng.
- Cấu hình `scenario.test_sequence` và kiểm tra thứ tự hành động bằng `molecule matrix`.
- Hiểu các pha bổ sung `dependency`, `syntax`, `idempotence`, `side_effect` và `cleanup`.
- Đọc và thực hành một scenario Ansible-native chạy role trên container Podman.
- Giải thích vì sao kiểm tra idempotence và kiểm tra hậu điều kiện là **hai tiêu chí khác nhau**.
- Gỡ lỗi khi một pha thất bại và thu hồi đúng tài nguyên thử nghiệm.

## 2. Molecule, scenario, action và sequence

**Molecule** là công cụ kiểm thử nội dung Ansible như role, playbook và collection. Nó gọi các công cụ Ansible để tạo môi trường, chạy automation và kiểm tra trạng thái, chứ không phải một phiên bản thay thế cho `ansible-playbook`.

**Scenario** là một trường hợp kiểm thử có cấu hình, inventory, playbook và vòng đời riêng. Ví dụ, một role cấu hình web server có thể được thử trên nhiều nền tảng:

| Scenario | Câu hỏi cần trả lời |
| --- | --- |
| `default` | Role hoạt động trên môi trường Linux thử nghiệm cơ bản không? |
| `ubuntu` | Role có xử lý đúng package/service theo Ubuntu không? |
| `rocky9` | Role có hoạt động với Rocky Linux 9 và systemd không? |
| `nonroot` | Vai trò của tài khoản thường và yêu cầu nâng quyền có đúng không? |
| `tls` | Template và cấu hình HTTPS có đúng hậu điều kiện không? |

Tên scenario **không tự chuẩn bị đúng hệ điều hành**. Mỗi scenario phải lựa chọn image/VM, inventory, connection plugin và assertions tương ứng. Test trên một container tối giản không đủ chứng minh tính tương thích với tất cả hệ điều hành hoặc những host có systemd, kernel và mạng phức tạp.

Molecule có ba thành phần cần phân biệt:

- **Action:** một hành động có mục đích, ví dụ `create` hoặc `verify`; nhiều action gắn với playbook cùng tên.
- **Sequence:** danh sách các action chạy theo một thứ tự được cấu hình.
- **Subcommand:** lệnh như `molecule test` hoặc `molecule converge`; tùy subcommand, Molecule chạy một action hoặc một sequence.

Sơ đồ tư duy của năm pha chính:

```mermaid
flowchart LR
    A["create<br/>Tạo môi trường"] --> B["prepare<br/>Tạo tiền điều kiện"]
    B --> C["converge<br/>Áp dụng role"]
    C --> D["verify<br/>Xác minh trạng thái"]
    D --> E["destroy<br/>Thu hồi môi trường"]
```

## 3. Năm pha làm gì, và không nên làm gì?

| Pha | Mục đích | Ví dụ | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **`create`** | Cấp phát môi trường test và chờ kết nối sẵn sàng | Tạo VM hoặc container, chuẩn bị network | Tạo sẵn file cấu hình mà role cần tạo |
| **`prepare`** | Tạo dữ liệu đầu vào, công cụ phụ trợ, fixture | Cài công cụ kiểm tra, file mẫu hoặc mock service | Làm hộ nhiệm vụ chính của role |
| **`converge`** | Chạy **đúng mã Ansible cần kiểm thử** | `include_role` hoặc `import_playbook` | Viết lại logic role thành một bản sao trong test |
| **`verify`** | Đọc trạng thái thực tế và assert hậu điều kiện | Kiểm tra file, mode, package, service, HTTP API | Sửa cấu hình để cho test pass |
| **`destroy`** | Thu hồi tài nguyên do scenario sở hữu | Xóa container/VM/network thử nghiệm | Dọn nhầm tài nguyên khác hoặc production |

Một cách nhớ là: **create tạo nơi để test, prepare tạo điều kiện để test, converge làm việc cần test, verify chứng minh kết quả, destroy dọn nơi test**.

Ví dụ role phải cài Nginx. Nếu `prepare.yml` đã cài Nginx, còn `verify.yml` chỉ kiểm tra Nginx có tồn tại, test có thể pass dù role bị mất task cài package. Giải pháp là chỉ cài các **dependency của bài test** trong prepare; công việc thuộc phạm vi role phải được thực hiện trong converge.

## 4. Molecule còn những pha quan trọng nào?

Chuỗi kiểm thử thực tế thường có nhiều hơn năm pha:

| Action | Ý nghĩa |
| --- | --- |
| `dependency` | Cài collections/roles phục vụ scenario, thường qua Ansible Galaxy |
| `syntax` | Kiểm tra cú pháp các playbook mà Molecule có thể phân tích |
| `idempotence` | Thực thi lại converge rồi kiểm tra không có thay đổi ngoài dự kiến |
| `side_effect` | Chủ động tạo tác động hoặc sự cố mô phỏng để thử khả năng xử lý |
| `cleanup` | Dọn fixture hoặc dữ liệu phụ trợ trước khi tiếp tục/đóng test |

Một chuỗi đầy đủ được Molecule mô tả có thể là:

```text
dependency → cleanup → destroy → syntax → create → prepare
           → converge → idempotence → side_effect → verify
           → cleanup → destroy
```

**Đây không phải thứ tự bất biến.** Trong `molecule.yml`, project có thể ghi đè `scenario.test_sequence`. Muốn biết chính xác action nào được gọi, hãy đọc cấu hình và chạy `molecule matrix test`; đừng chỉ suy luận theo tên của subcommand.

Tại sao `destroy` có thể xuất hiện hai lần? Lần đầu loại bỏ tài nguyên cũ từ một lượt test trước; lần cuối thu hồi tài nguyên mà lượt hiện tại đã tạo. Tác dụng này chỉ đúng trong phạm vi tài nguyên **do scenario sở hữu**, nên tạo/xóa phải có tên và phạm vi rõ ràng.

## 5. Ví dụ xuyên suốt: kiểm thử standalone role trên Podman

Ta xây dựng một role đơn giản tên `my_role`. Role tạo file `/tmp/molecule_role_marker` với nội dung cố định và quyền `0644`. Scenario sẽ:

1. **create:** dựng một container Linux tạm bằng Podman.
2. **prepare:** tạo một file fixture riêng, chứng minh điều kiện đầu vào đã chuẩn bị.
3. **converge:** gọi chính role `my_role`.
4. **verify:** assert file role tạo có nội dung/quyền đúng và fixture tồn tại.
5. **destroy:** xóa đúng container vừa dựng.

Bài dùng **cấu hình Ansible-native của Molecule** như trong tài liệu hiện hành, với inventory và playbook trực tiếp, thay vì cấu hình driver kiểu cũ `driver.name: docker`.

### Điều kiện thực hành

Trên **máy điều khiển Linux** cần có Python, `ansible-core`, `molecule` và Podman tương thích; tài khoản đang chạy phải được phép tạo container và truy cập image registry hoặc image đã có sẵn.

Kiểm tra môi trường trước:

```bash
ansible --version
molecule --version
podman --version
```

Cần cài các công cụ theo hướng dẫn phiên bản đang dùng trước khi thực hành. Đối với pipeline, nên quản lý phiên bản Molecule, Ansible, Python, Podman, image và collections để kết quả giữa các runner có thể tái tạo.

### Cấu trúc thư mục

```text
my_role/
├── tasks/
│   └── main.yml
└── molecule/
    └── default/
        ├── molecule.yml
        ├── requirements.yml
        ├── inventory/
        │   └── hosts.yml
        ├── create.yml
        ├── prepare.yml
        ├── converge.yml
        ├── verify.yml
        └── destroy.yml
```

Trong một role **mới** có thể chạy:

```bash
cd my_role
molecule init scenario default
```

Lệnh init tạo bộ khung; tiếp theo thay nội dung các file theo ví dụ. Nếu scenario đã có dữ liệu, kiểm tra trước khi dùng init để tránh ghi đè công việc hiện hữu. Tất cả các file ví dụ ở đây là **file giả định của bài học**, không phải thay đổi đã được thực hiện trên một host ngoài môi trường thực hành.

## 6. Role thực sự được kiểm thử

File `my_role/tasks/main.yml`:

```yaml
---
- name: Ensure the expected role marker exists
  ansible.builtin.copy:
    content: "configured by my_role\n"
    dest: /tmp/molecule_role_marker
    mode: "0644"
```

Đây là logic cần được kiểm thử. Nếu file chưa tồn tại, Ansible tạo file. Nếu file đã có đúng nội dung và mode, chạy lại thường không phát sinh thay đổi. Một role thực tế có thể dùng Jinja2 template, handler, systemd service, file Vault hoặc package, nhưng cách phân chia pha kiểm thử vẫn tương tự.

## 7. Cấu hình `molecule.yml` và test sequence

File `my_role/molecule/default/molecule.yml`:

```yaml
---
ansible:
  cfg:
    defaults:
      roles_path: ${MOLECULE_PROJECT_DIRECTORY}/../
  executor:
    args:
      ansible_playbook:
        - --inventory=inventory/

dependency:
  name: galaxy
  options:
    requirements-file: ${MOLECULE_SCENARIO_DIRECTORY}/requirements.yml

scenario:
  test_sequence:
    - dependency
    - destroy
    - syntax
    - create
    - prepare
    - converge
    - idempotence
    - verify
    - destroy
```

**Giải thích từng phần:**

- `MOLECULE_PROJECT_DIRECTORY` trỏ tới thư mục role. `roles_path` đặt về thư mục cha, để Ansible tìm được role tên `my_role`.
- `--inventory=inventory/` cung cấp inventory của scenario cho Ansible executor trong cấu hình này.
- `MOLECULE_SCENARIO_DIRECTORY` trỏ tới đúng scenario để tìm file requirements.
- `dependency: galaxy` yêu cầu Molecule cài các collection cần thiết trước khi dựng môi trường.
- `scenario.test_sequence` mô tả **thứ tự `molecule test` của chính ví dụ**. Nó kiểm tra cả cú pháp, idempotence và hậu điều kiện rồi thu hồi container.

Nếu cấu hình khác không có `prepare` trong test_sequence thì file `prepare.yml` tồn tại **không tự bảo đảm được chạy trong `molecule test`**. Tương tự, bỏ `idempotence` nghĩa là sequence sẽ không tự kiểm tra chạy lặp.

## 8. Dependency và inventory thuộc scenario

File `my_role/molecule/default/requirements.yml`:

```yaml
---
collections:
  - name: containers.podman
    version: ">=1.10.0"
```

Ngưỡng phiên bản trên theo ví dụ hướng dẫn Molecule, dùng để minh họa cách khai báo dependency. Đối với CI, hãy chọn và **pin chính xác một phiên bản đã kiểm chứng** để tránh khác biệt do cập nhật collection ngoài ý muốn.

File `my_role/molecule/default/inventory/hosts.yml`:

```yaml
---
all:
  children:
    molecule:
      hosts:
        molecule-role-lab:
          ansible_connection: containers.podman.podman
          container_image: quay.io/centos/centos:stream9
          container_command: sleep 1d
          container_privileged: false
```

Các giá trị có ý nghĩa:

- Nhóm `molecule` tập hợp container cần kiểm thử.
- `ansible_connection: containers.podman.podman` cho phép Ansible thực thi task **trong container** qua Podman connection plugin.
- `container_image` là image được `create` sử dụng.
- `container_command` giữ container sống trong thời gian thử nghiệm.
- `container_privileged: false` giữ ví dụ không cần privileged container.

Tên `molecule-role-lab` là **tài nguyên test tạm trên host Podman**. Khi CI chạy song song hoặc nhiều người dùng chung host, hãy tạo tên/namespace riêng để tránh xung đột và tránh `destroy` xóa nhầm container khác.

## 9. `create.yml`: tạo môi trường và kiểm tra kết nối

File `my_role/molecule/default/create.yml`:

```yaml
---
- name: Create test containers
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Start containers from Molecule inventory
      containers.podman.podman_container:
        name: "{{ item }}"
        hostname: "{{ item }}"
        image: "{{ hostvars[item].container_image }}"
        command: "{{ hostvars[item].container_command }}"
        privileged: "{{ hostvars[item].container_privileged }}"
        state: started
      loop: "{{ groups['molecule'] }}"

    - name: Wait until test nodes are reachable
      ansible.builtin.wait_for_connection:
        timeout: 30
      delegate_to: "{{ item }}"
      loop: "{{ groups['molecule'] }}"
```

`create` trong ví dụ thực thi trên **localhost của control node** để gọi Podman. Task `wait_for_connection` được delegate tới từng host test để xác nhận Ansible có thể thực thi bên trong container.

**Không tạo file `/tmp/molecule_role_marker` ở bước này:** nếu create tự tạo đúng file mà role đáng ra phải tạo, kết quả verify sau này có thể “xanh giả” dù converge lỗi. Với scenario cloud/VM, create cũng có thể dựng tài nguyên thật; phải dùng đúng tài khoản sandbox và namespace riêng.

## 10. `prepare.yml`: chỉ chuẩn bị tiền điều kiện

File `my_role/molecule/default/prepare.yml`:

```yaml
---
- name: Prepare independent test prerequisites
  hosts: molecule
  gather_facts: false

  tasks:
    - name: Create a test-only fixture
      ansible.builtin.copy:
        content: "fixture created by prepare\n"
        dest: /tmp/molecule_prepared_fixture
        mode: "0644"
```

Fixture này **không phải** file đầu ra của role. Trong thực tế, prepare có thể cài gói hỗ trợ kiểm thử, thiết lập mock service, tạo dữ liệu đầu vào hoặc phân quyền cho môi trường thử nghiệm.

Ranh giới cần giữ:

- `prepare` tạo điều kiện để test có thể chạy.
- `converge` tạo trạng thái mong muốn theo vai trò thực của role.
- `verify` chứng minh trạng thái thực tế sau khi chạy.

Nếu role chịu trách nhiệm cài Nginx, không cài trước Nginx trong prepare chỉ để verify dễ pass. Nếu role có nhiệm vụ tạo thư mục ứng dụng, cũng không dựng sẵn chính thư mục đó trong prepare nếu mục tiêu là kiểm tra role thực hiện hành vi này.

## 11. `converge.yml`: gọi chính role cần kiểm thử

File `my_role/molecule/default/converge.yml`:

```yaml
---
- name: Converge actual role
  hosts: molecule
  gather_facts: false

  tasks:
    - name: Apply my_role
      ansible.builtin.include_role:
        name: my_role
```

Đây là hành động cốt lõi của scenario: `include_role` gọi **đúng mã role** cần kiểm tra. Việc viết một task `copy` độc lập ngay trong converge để mô phỏng nội dung role sẽ làm test không còn kiểm chứng mã thực.

Trong một collection, có thể tham chiếu role bằng FQCN như `my_namespace.my_collection.my_role`. Đối với project kiểm thử cả playbook, có thể dùng `ansible.builtin.import_playbook` trong converge để chạy playbook thực cần thử.

Lệnh `molecule converge` **có thể thay đổi trạng thái test instance**. Nó không phải bước chỉ đọc; các mô phỏng tác động cần dùng mô hình kiểm tra phù hợp và không chạy ngoài sandbox.

## 12. `verify.yml`: assert hậu điều kiện

File `my_role/molecule/default/verify.yml`:

```yaml
---
- name: Verify role outcome
  hosts: molecule
  gather_facts: false

  tasks:
    - name: Inspect file created by the role
      ansible.builtin.stat:
        path: /tmp/molecule_role_marker
      register: role_marker

    - name: Assert marker exists and has the correct mode
      ansible.builtin.assert:
        that:
          - role_marker.stat.exists
          - role_marker.stat.isreg
          - role_marker.stat.mode == '0644'
        fail_msg: The role did not create the expected marker

    - name: Read content of role marker
      ansible.builtin.slurp:
        src: /tmp/molecule_role_marker
      register: role_content

    - name: Inspect preparation fixture
      ansible.builtin.stat:
        path: /tmp/molecule_prepared_fixture
      register: fixture

    - name: Assert expected content and completed preparation
      ansible.builtin.assert:
        that:
          - (role_content.content | b64decode | trim) == 'configured by my_role'
          - fixture.stat.exists
          - fixture.stat.isreg
        fail_msg: Role output or preparation is incorrect
```

**Điều gì được chứng minh?** Role tạo file thực trên test container; file là regular file, có mode `0644`, nội dung đúng; bước prepare cũng đã cung cấp fixture như mong đợi.

`slurp` đọc file trên managed node, nội dung trả về ở dạng base64 nên phải dùng `b64decode` để đối chiếu. Test dùng `stat` và `assert` thay vì chỉ dựa vào `PLAY RECAP: ok=...`. Nếu file không tồn tại hoặc nội dung khác, verify phải **thất bại**, không nên tự viết file cho đúng.

Với ứng dụng thật, nên thêm hậu điều kiện liên quan tới chất lượng dịch vụ: systemd `active`, API trả HTTP 200, port lắng nghe, cấu hình được render đúng hoặc package phiên bản phù hợp. Nếu nội dung file chứa secrets, tránh `slurp`/log dữ liệu thật một cách không được kiểm soát, đồng thời dùng `no_log: true` ở vị trí thích hợp.

## 13. `destroy.yml`: chỉ xóa tài nguyên do scenario sở hữu

File `my_role/molecule/default/destroy.yml`:

```yaml
---
- name: Destroy Molecule test containers
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Remove only named test containers
      containers.podman.podman_container:
        name: "{{ item }}"
        state: absent
      loop: "{{ groups['molecule'] }}"
```

`destroy` của ví dụ chạy trên control node và xóa những container **được khai báo rõ trong inventory của scenario**. Với container đã không còn tồn tại, `state: absent` thường giúp chạy lại an toàn.

Với VM/cloud, cần xóa đúng instance, network hoặc disk do scenario đã tạo; không dùng selector “xóa tất cả” trên môi trường được chia sẻ. Có thể cần dùng tag/label nhận diện tài nguyên và bước cleanup sau lỗi để tránh tài nguyên tính phí bị bỏ sót.

**Phân biệt:** `destroy` thu hồi môi trường, còn `cleanup` (nếu có) thường dọn dữ liệu tạm hoặc khôi phục fixture **bên trong môi trường còn tồn tại**. Nếu muốn xem trạng thái sau converge để gỡ lỗi, dùng lệnh từng pha rồi destroy khi đã kiểm tra xong.

## 14. Thực hành chạy scenario

Các lệnh sau được chạy từ thư mục role `my_role` trong lab đã có Molecule/Ansible/Podman:

### Kiểm tra scenario và sequence

```bash
molecule list
molecule matrix test -s default
```

`molecule matrix` hiển thị sequence theo **cấu hình thực tế**, giúp thấy được prepare có chạy trước converge, verify chạy sau converge và destroy xuất hiện ở cuối.

### Chạy toàn bộ test

```bash
molecule test -s default
```

Với `test_sequence` trong ví dụ, thứ tự là:

| Thứ tự | Action | Kết quả dự kiến |
| --- | --- | --- |
| 1 | `dependency` | Cài collection `containers.podman` theo requirements |
| 2 | `destroy` | Dọn container cũ của scenario (nếu có) |
| 3 | `syntax` | Kiểm tra cú pháp các playbook |
| 4 | `create` | Tạo và kết nối `molecule-role-lab` |
| 5 | `prepare` | Tạo `/tmp/molecule_prepared_fixture` |
| 6 | `converge` | Role tạo `/tmp/molecule_role_marker` |
| 7 | `idempotence` | Chạy lại converge; dự kiến không có `changed` |
| 8 | `verify` | Assert file, mode, nội dung và fixture |
| 9 | `destroy` | Xóa container test |

Đây là **thứ tự của ví dụ**, không phải lời khẳng định rằng tất cả cấu hình Molecule đều chạy như vậy. Khi một pha lỗi, xem output cụ thể và không đánh dấu test hoàn thành nếu chưa có verify pass.

### Chạy riêng từng pha để gỡ lỗi

```bash
# Tạo test instance (chuỗi create có thể bao gồm dependency/prepare).
molecule create -s default

# Chạy prepare trực tiếp trên instance đã tồn tại.
molecule prepare -s default

# Áp dụng role lên test instance.
molecule converge -s default

# Kiểm tra trạng thái hiện tại.
molecule verify -s default

# Thu hồi tài nguyên sau khi đã kiểm tra.
molecule destroy -s default
```

Các subcommand không nhất thiết chỉ thực hiện **một** action. Chẳng hạn, chuỗi của `molecule converge` trong Molecule hiện hành có thể gọi `dependency`, `create`, `prepare` và `converge`. Dùng:

```bash
molecule matrix create -s default
molecule matrix converge -s default
molecule matrix destroy -s default
```

để xem đúng sequence trước khi thực thi. `molecule verify` độc lập không tự bảo đảm tạo lại instance; nếu đã destroy môi trường, verify sẽ thất bại vì không có đích để kiểm tra.

Khi cần chi tiết hơn:

```bash
molecule --debug test -s default
```

Không chia sẻ nguyên vẹn log debug chứa credentials, tokens hoặc thông tin nội bộ.

## 15. `idempotence` và `verify` khác nhau

**Idempotence** trả lời: “Sau khi áp dụng cấu hình lần đầu, chạy lại có tạo thay đổi không cần thiết không?” Molecule thường chạy lại converge và đánh giá kết quả `changed` lần hai.

**Verify** trả lời: “Trạng thái thu được có đúng yêu cầu không?” Một role có thể tạo sai cổng `8081` thay vì `8080`, nhưng lần chạy thứ hai vẫn báo `ok` vì `8081` đã tồn tại. Khi đó idempotence **pass**, nhưng verify phải **fail** nếu kiểm tra đúng cổng mong đợi.

| Tình huống | Idempotence | Verify |
| --- | --- | --- |
| Task luôn báo `changed` dù đã đúng | Có thể fail | Có thể pass |
| Tạo file với nội dung sai nhưng ổn định | Có thể pass | Phải fail nếu assert đúng nội dung |
| File đúng nhưng service không chạy | Có thể pass | Fail nếu kiểm tra service |
| File có quyền sai nhưng không đổi qua các lần chạy | Có thể pass | Fail nếu assert mode |
| Prepare đã tạo hộ đầu ra của role | Có thể pass | Có thể pass **giả** nếu test thiết kế không đúng |

Không đặt `changed_when: false` tùy tiện để ép test idempotence pass, vì nó có thể che giấu thay đổi thực. Với role có hành động luôn thay đổi theo thiết kế, cần xác định hành vi mong đợi và kiểm tra theo mục tiêu nghiệp vụ.

## 16. Tổ chức nhiều scenario và shared state

Với standalone role, có thể tạo nhiều thư mục:

```text
my_role/
├── tasks/main.yml
└── molecule/
    ├── default/
    │   ├── molecule.yml
    │   ├── create.yml
    │   ├── prepare.yml
    │   ├── converge.yml
    │   ├── verify.yml
    │   └── destroy.yml
    └── other_os/
        ├── molecule.yml
        ├── create.yml
        ├── prepare.yml
        ├── converge.yml
        ├── verify.yml
        └── destroy.yml
```

Mặc định, scenario **độc lập** và quản lý vòng đời/state riêng. Điều đó giúp giảm tình trạng scenario A để lại dữ liệu làm scenario B pass tình cờ, nhưng có thể tốn thời gian tạo nhiều VM.

Molecule hỗ trợ `shared_state: true` khi muốn dùng chung môi trường. Khi cấu hình shared state, scenario `default` có thể sở hữu create/destroy, các scenario khác chỉ thực hiện prepare/converge/verify/cleanup trên tài nguyên dùng chung. Cần thiết kế inventory, thứ tự `molecule test --all` và quá trình dọn dẹp phù hợp; nếu mọi scenario đều tự destroy, scenario tiếp theo sẽ mất hạ tầng.

Với **collection**, scenario thường nằm tại `extensions/molecule/<scenario>/`, có thể có `extensions/molecule/config.yml` để dùng chung cấu hình. Cách đặt file và lệnh khởi tạo khác một standalone role nên cần theo hướng dẫn cho loại artifact.

## 17. Khi nào cần `side_effect` và `cleanup`?

Một scenario tích hợp có thể cần mô phỏng thêm sự cố: kết nối database tạm ngắt, service phụ trợ dừng, hoặc cấu hình upstream thay đổi. Khi đó:

- `side_effect` tạo điều kiện phụ để kiểm tra phản ứng hoặc khả năng phục hồi.
- `verify` kiểm tra hệ thống có đáp ứng hậu điều kiện sau biến cố.
- `cleanup` khôi phục fixture hoặc xóa dữ liệu tạm đã dùng trong bài test.
- `destroy` xóa hạ tầng thử nghiệm.

Ví dụ `cleanup.yml` nếu scenario cần xóa riêng fixture:

```yaml
---
- name: Clean test fixture
  hosts: molecule
  gather_facts: false
  tasks:
    - name: Remove only the prepare fixture
      ansible.builtin.file:
        path: /tmp/molecule_prepared_fixture
        state: absent
```

Nếu thêm file này, phải đưa `cleanup` vào đúng vị trí trong `test_sequence`, chẳng hạn **sau verify, trước destroy**. Không cleanup trước verify khi verify cần đọc dữ liệu mà cleanup đã xóa.

Không mô phỏng phá mạng, xóa dữ liệu hoặc tắt dịch vụ trên máy production. Các kịch bản có `side_effect` nên chạy trong sandbox có kế hoạch hoàn nguyên.

## 18. Gỡ lỗi theo pha và tránh test pass giả

| Triệu chứng | Pha điều tra trước | Gợi ý |
| --- | --- | --- |
| Không tìm thấy module `containers.podman.podman_container` | `dependency` / `create` | Kiểm tra collection và `ansible-galaxy collection list` |
| `podman: command not found` | `create` / `destroy` | Cài Podman trên control node, kiểm tra PATH |
| Container tạo được nhưng không kết nối được | `create` | Image, connection plugin, container readiness |
| Prepare không chạy dù có file | Sequence / `prepare` | Kiểm tra `molecule matrix` và vị trí file |
| `include_role` không tìm thấy `my_role` | `converge` | Kiểm tra `roles_path`, cấu trúc và tên role |
| Converge thành công nhưng file sai | `verify` | Kiểm tra biến, file đích, task skip, assertions |
| Lần hai vẫn báo `changed` | `idempotence` | Tìm task restart, shell, timestamp, dữ liệu ngẫu nhiên |
| Verify thất bại do không có host | `verify` | Create/converge chưa chạy hoặc đã destroy |
| Container còn tồn tại sau test lỗi | `destroy` | Xem quyền, tên resource và cách dọn dẹp |
| CI fail nhưng laptop pass | Nhiều pha | Khác phiên bản, runner, quyền, image, mạng hoặc secrets |

Các nguyên tắc xử lý:

1. Xem matrix trước để biết action nào **đã được lên lịch**.
2. Nếu lỗi trong create, xử lý image/provider, Podman hoặc connection trước khi sửa role.
3. Nếu converge lỗi, kiểm tra **mã role thật**, không viết một bản sao dễ chạy hơn.
4. Nếu verify lỗi, đối chiếu hậu điều kiện; không xóa assertion đúng chỉ để test xanh.
5. Sau khi điều tra, thu hồi tài nguyên bằng destroy với phạm vi chính xác.

## 19. Molecule trong Git, pull request và CI/CD

Một quy trình CI có thể theo thứ tự:

```mermaid
flowchart LR
    A["PR sửa role"] --> B["Lint / syntax"]
    B --> C["Molecule test<br/>sandbox"]
    C --> D["Xem assertion và kết quả"]
    D --> E["Review / merge"]
    E --> F["Staging / rollout"]
```

Với hạ tầng quản lý nhiều máy, cần đặc biệt xem:

- **Isolation:** CI runner chỉ được tạo/xóa tài nguyên kiểm thử được cấp quyền, không dùng inventory production cho Molecule.
- **Phiên bản:** giữ cùng bộ Ansible, Molecule, collection, Python và image/provider được kiểm chứng.
- **Bí mật:** dùng fixture giả; nếu phải dùng Vault/secret backend, giới hạn danh tính CI và không ghi secrets vào log/artifact.
- **Tái chạy:** test độc lập với dữ liệu còn sót, có bước dọn đầu/cuối, có thể rerun sau lỗi.
- **Tính đúng:** verify kiểm tra hành vi người dùng cần chứ không chỉ role báo `ok`.
- **Giới hạn:** một container test không tái tạo đầy đủ systemd, kernel, mạng, quyền và tải production; vẫn cần staging/integration test phù hợp.

Git ghi lại chính xác nội dung role và scenario; PR giúp xem xét vì sao thay đổi, CI tự động chạy test. Tuy nhiên, **Molecule pass không đồng nghĩa có thể triển khai tức thì lên toàn bộ production**: điều kiện mạng, dữ liệu thực, phiên bản hệ điều hành và quyền truy cập có thể khác môi trường thử nghiệm.

## 20. Bài tập tự kiểm tra

### Bài tập 1 — Prepare che lỗi role

Role được giao cài package `nginx`, nhưng `prepare.yml` đã cài sẵn `nginx` và `verify.yml` chỉ kiểm tra package tồn tại.

**Câu hỏi:** bài test có thể pass giả không? Sửa như thế nào?

**Đáp án:** Có. Prepare làm hộ chức năng cần kiểm thử. Đưa nhiệm vụ cài package về role; prepare chỉ cài các dependency phục vụ việc test, không cài thay package là mục tiêu của role.

### Bài tập 2 — Sequence thiếu idempotence

```yaml
scenario:
  test_sequence:
    - create
    - prepare
    - converge
    - verify
    - destroy
```

**Câu hỏi:** `molecule test` có tự kiểm tra lần chạy converge thứ hai không?

**Đáp án:** Không. Trong sequence không có action `idempotence`. Nếu cần, thêm action này hoặc chạy một phép kiểm tra lặp phù hợp và xác minh matrix trước.

### Bài tập 3 — Verify thất bại

Role tạo file marker có nội dung `hello` nhưng verify yêu cầu `configured by my_role`. Trong trường hợp nào cần sửa role, khi nào cần sửa verify?

**Đáp án:** Nếu yêu cầu mong đợi đúng là `configured by my_role`, phải sửa role; chỉ sửa verify khi yêu cầu đã thay đổi hợp lệ. Không biến test thành thao tác tạo nội dung đúng để che lỗi.

### Bài tập 4 — Shared state

Hai scenario cùng dùng một VM đắt đỏ. Scenario A destroy VM trước khi scenario B kiểm tra xong.

**Câu hỏi:** thiết kế thế nào?

**Đáp án:** Cho một scenario quản lý lifecycle dùng chung với `shared_state` và trình tự chạy phù hợp; các scenario còn lại không tự destroy tài nguyên. Nếu không quản lý được shared state an toàn, hãy giữ mỗi scenario một môi trường riêng.

### Câu hỏi nhanh

1. `create` khác `prepare` ở điểm nào?
2. `converge` cần gọi mã nào để bài test phản ánh đúng production?
3. `verify` nên kiểm tra gì ngoài kết quả `PLAY RECAP`?
4. Vì sao role idempotent vẫn có thể cấu hình sai?
5. Tại sao `molecule verify` riêng có thể lỗi sau `molecule destroy`?

**Đáp án:** (1) Create dựng hạ tầng, prepare dựng tiền điều kiện. (2) Chính role/playbook cần kiểm tra. (3) File, quyền, service, API hoặc hậu điều kiện thực tế. (4) Trạng thái sai vẫn có thể ổn định khi chạy lại. (5) Test instance đã bị xóa nên không còn đích để quan sát.

## 21. Checklist trước khi đưa scenario vào CI

- [ ] Scenario có mục tiêu và môi trường đại diện rõ ràng.
- [ ] Inventory chỉ trỏ vào hạ tầng test và đúng connection plugin.
- [ ] `create` chỉ tạo tài nguyên thuộc sở hữu scenario.
- [ ] `prepare` cung cấp fixture/dependency, không làm hộ công việc chính của role.
- [ ] `converge` gọi đúng mã role/playbook cần kiểm thử.
- [ ] `verify` có assertions cụ thể, chỉ quan sát và trả lỗi khi không đạt.
- [ ] `idempotence` nằm trong test_sequence nếu cần bảo đảm chạy lặp.
- [ ] `cleanup`/`destroy` thu hồi đúng resource, không ảnh hưởng tài nguyên ngoài phạm vi.
- [ ] `molecule matrix test` đã được xem xét trước khi chạy.
- [ ] Các versions Molecule/Ansible/collection và môi trường chạy được quản lý nhất quán.
- [ ] Credentials, Vault secrets và log CI được bảo vệ.
- [ ] Có bằng chứng test và kế hoạch staging/rollback riêng cho thay đổi production.

## Ghi nhớ

- **Scenario** là một đơn vị kiểm thử có cấu hình và vòng đời riêng.
- **`create → prepare → converge → verify → destroy`** là logic cốt lõi; sequence thực tế do `molecule.yml` quyết định.
- **Prepare tạo điều kiện, converge chạy mã thật, verify kiểm tra hậu điều kiện.** Trộn vai trò các bước có thể làm test pass giả.
- **`idempotence` kiểm tra khả năng chạy lại, `verify` kiểm tra kết quả đúng**; cần cả hai khi phù hợp.
- **Destroy chỉ dọn tài nguyên thử nghiệm**, đặc biệt cẩn trọng với cloud hoặc môi trường CI dùng chung.
- **Molecule giảm rủi ro trước khi triển khai**, nhưng không thay thế staging, kiểm tra thay đổi và giám sát production.

### Tài liệu tham khảo

- [Ansible Molecule — Test a role](https://docs.ansible.com/projects/molecule/getting-started-roles/): minh họa role test với Podman, inventory, create/converge/verify/destroy.
- [Ansible Molecule — Workflow Reference](https://docs.ansible.com/projects/molecule/workflow/): mô tả actions, sequences, prepare, verify, idempotence và cleanup.
- [Ansible Molecule — Configuration](https://docs.ansible.com/projects/molecule/configuration/): `scenario.test_sequence`, dependency, biến Molecule và `shared_state`.
- [Ansible Molecule — Command Line Reference](https://docs.ansible.com/projects/molecule/usage/): `molecule test`, `matrix` và cách chọn scenario.
- [Ansible Molecule — Test a collection](https://docs.ansible.com/projects/molecule/getting-started-collections/): cấu trúc `extensions/molecule` và kiểm thử collection.
- [Ansible — Reusing Ansible artifacts](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse.html): cách sử dụng roles/playbooks trong Ansible.
