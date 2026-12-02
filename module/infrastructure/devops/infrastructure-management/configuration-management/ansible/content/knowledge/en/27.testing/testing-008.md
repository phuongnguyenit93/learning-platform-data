# Kiểm tra idempotence trong Molecule và đánh giá ngoại lệ có chủ đích

> **Chương:** Kiểm thử  
> **Phạm vi module:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — làm chủ tự động hóa cấu hình hạ tầng với inventory, kết nối, playbook, module và biến Jinja2; tổ chức roles/collections, bảo vệ bí mật bằng Ansible Vault, kiểm tra thay đổi trước khi chạy và vận hành nhiều máy nhất quán.

## 1. Bối cảnh: chạy lại playbook không được gây thay đổi ngoài dự kiến

Một role Ansible thiết lập ứng dụng có thể cài gói, tạo tài khoản dịch vụ, tạo tệp cấu hình và bảo đảm service đang chạy. Lần triển khai đầu tiên thường tạo thay đổi thực tế. Khi chạy lại với **cùng đầu vào và trạng thái đã được thiết lập đúng**, phần lớn task cấu hình phải báo `ok` và không làm thay đổi hệ thống.

Tính chất này gọi là **idempotence**: áp dụng lại cùng phép cấu hình không làm trạng thái mong muốn biến đổi thêm. Có thể biểu diễn:

~~~text
Cấu hình mong muốn: D
Trạng thái ban đầu: S0

converge(S0, D) = S1
converge(S1, D) = S1

Lần đầu: có thể thay đổi.
Lần sau: nếu không có drift hoặc đầu vào mới, không cần thay đổi.
~~~

Tuy nhiên, trong thực tế có những hoạt động **cố ý tạo side effect ở mỗi lần gọi**: gửi sự kiện kiểm toán, chạy tác vụ chuyển đổi dữ liệu khi phát hành, xoay credential theo yêu cầu hoặc chủ động khởi động lại service vào đợt bảo trì. Những hoạt động đó phải được phân biệt với lỗi idempotence và có tiêu chí chấp nhận riêng.

**Molecule** là công cụ tổ chức vòng đời kiểm thử Ansible role/playbook/collection trên môi trường thử nghiệm. Bước `idempotence` của Molecule dựa vào cơ chế báo cáo thay đổi của Ansible: nó chạy lại `converge` và kiểm tra lần chạy sau có task nào báo `changed` không. Vì thế, kiểm tra idempotence không chỉ là “chạy hai lần”, mà còn là **đọc đúng ý nghĩa của các thay đổi được báo cáo** và chứng minh trạng thái cuối là đúng.

### Mục tiêu sau bài học

- Hiểu ý nghĩa của idempotence ở mức task, role và kịch bản Molecule.
- Cấu hình một scenario có đủ `converge`, `idempotence` và `verify`.
- Tạo role mẫu dễ quan sát: lần đầu có thay đổi, lần thứ hai `changed=0`.
- Phát hiện task báo thay đổi sai hoặc tạo thay đổi thật ở mỗi lần chạy.
- Dùng đúng module khai báo, `changed_when`, `creates/removes`, handler và điều kiện.
- Đánh giá ngoại lệ **có chủ đích, có phạm vi, có kiểm chứng** thay vì lờ lỗi.
- Kết hợp Molecule với inventory, roles, collections, Vault và kiểm tra triển khai trên nhiều host.

## 2. Idempotence: ba câu hỏi không được nhầm lẫn

### 2.1. Task có đổi trạng thái thực tế không?

Ví dụ khai báo:

~~~yaml
- name: Đảm bảo thư mục ứng dụng tồn tại
  ansible.builtin.file:
    path: /opt/myapp
    state: directory
    owner: root
    group: root
    mode: "0755"
~~~

Lần đầu task có thể tạo thư mục và báo `changed`; lần sau với owner/mode không đổi sẽ báo `ok`. Nếu ai đó sửa mode thành `0777` giữa hai lượt, role báo `changed` để đưa về `0755`: đó là thay đổi **đúng**, không phải mất idempotence khi đầu vào và trạng thái trước lần sau đã khác.

### 2.2. Ansible có báo `changed` chính xác không?

Một task gọi lệnh read-only như `cat` hoặc `java -version` bằng `ansible.builtin.command` vẫn có thể được Ansible đánh dấu `changed` mặc định. Điều này khiến bước idempotence của Molecule thất bại dù máy không bị thay đổi.

~~~yaml
- name: Đọc phiên bản Java (read-only)
  ansible.builtin.command: /usr/bin/java -version
  register: java_version
  changed_when: false
~~~

`changed_when: false` là hợp lý **vì lệnh chỉ đọc**. Nhưng đặt `changed_when: false` vào một task **thực sự ghi file hoặc thay trạng thái** sẽ che giấu lỗi quan sát: Molecule có thể báo xanh trong khi máy vẫn bị thay đổi. Đó là **false negative**, không phải cách sửa idempotence.

### 2.3. Trạng thái cuối có đúng yêu cầu không?

`changed=0` không đồng nghĩa cấu hình đúng. Một role có thể không làm gì trong cả hai lần vì `when` sai, dùng biến không hợp lệ hoặc không gọi task cần thiết. Molecule cần thêm `verify` để kiểm chứng đầu ra bằng những điều kiện độc lập, như:

- Tệp cấu hình tồn tại, đúng nội dung và permission.
- Service ở trạng thái mong đợi.
- Tài khoản hệ thống có group hoặc shell đúng yêu cầu.
- Endpoint ứng dụng đáp ứng điều kiện kiểm thử đã xác định.

| Kết quả sau converge | `changed` lần thứ hai | `verify` | Diễn giải |
|---|---:|---|---|
| Máy đúng trạng thái | 0 | PASS | Idempotence và tính đúng đắn đã được kiểm chứng trong scenario |
| Máy đúng trạng thái | Lớn hơn 0 | PASS | Có thay đổi dư thừa hoặc báo changed sai; cần điều tra |
| Máy sai trạng thái | 0 | FAIL | Có thể có lỗi logic hoặc task bị skip; `changed=0` chưa đủ |
| Máy sai trạng thái | Lớn hơn 0 | FAIL | Cấu hình không ổn định và/hoặc chưa đạt desired state |

## 3. Molecule kiểm tra idempotence ra sao?

Một scenario Molecule tổ chức các hành động (actions) như:

~~~mermaid
flowchart LR
    A["create\nTạo môi trường lab"] --> B["prepare\nChuẩn bị điều kiện thử"]
    B --> C["converge\nÁp dụng role"]
    C --> D["idempotence\nÁp dụng lại, yêu cầu changed=0"]
    D --> E["verify\nKiểm tra trạng thái cuối"]
    E --> F["destroy\nDọn môi trường lab"]
~~~

Trong một sequence đầy đủ, có thể thêm `dependency`, `syntax`, `cleanup` và `side_effect`. **Thứ tự hành động và khả năng chạy chúng do cấu hình scenario cùng phiên bản Molecule quyết định**, vì vậy không nên học thuộc một sequence duy nhất cho mọi repository.

### 3.1. Ý nghĩa các action

| Action | Thực hiện | Có thay trạng thái môi trường? |
|---|---|---|
| `dependency` | Cài role/collection dependency phục vụ scenario | Có thể thay môi trường controller |
| `create` | Khởi tạo instance/container/VM thử nghiệm | Có |
| `prepare` | Cài điều kiện tiền đề, dữ liệu fixture | Có |
| `converge` | Áp dụng role/playbook được kiểm thử | Thường có ở lần đầu |
| `idempotence` | Chạy lại logic converge, kiểm tra báo cáo thay đổi | Kỳ vọng không còn thay đổi |
| `verify` | Dùng assertion/test để chứng minh kết quả | Nên chỉ đọc và không tạo drift |
| `side_effect` | Mô phỏng sự kiện/đột biến phục vụ kiểm thử | Có chủ đích |
| `cleanup`, `destroy` | Dọn tài nguyên kiểm thử | Có |

**Cốt lõi:** Molecule không tự đọc toàn bộ filesystem để khẳng định không thay đổi. Nó sử dụng kết quả Ansible báo từ task. Khi có false positive/false negative, cần điều tra cơ chế `changed` của task tương ứng.

### 3.2. Phân biệt ba loại kiểm tra

- `molecule syntax`: phát hiện nhiều vấn đề cú pháp và khả năng phân giải role/module; không kiểm chứng trạng thái máy.
- `molecule converge`: áp dụng role lên môi trường thử; có thể báo thay đổi ở lần đầu.
- `molecule idempotence`: kiểm tra chạy lại không tạo thay đổi được Ansible báo; cần scenario đã được chuẩn bị hợp lệ.
- `molecule verify`: chạy các khẳng định đầu ra.
- `molecule test`: chạy sequence đầy đủ mà scenario cấu hình.

Có thể chạy lệnh trực tiếp từ thư mục role:

~~~bash
molecule test -s default

# Khi đang phát triển và môi trường thử đã được tạo:
molecule converge -s default
molecule idempotence -s default
molecule verify -s default

# Xem các action mà test sẽ thực thi
molecule matrix test -s default
~~~

Các lệnh giả định Molecule đã được cài đúng phiên bản và scenario `default` tồn tại. Chỉ dùng `molecule idempotence` trên môi trường đã có trạng thái cần thiết; để CI chạy lặp lại từ đầu, ưu tiên `molecule test` có sequence tạo/dọn môi trường.

## 4. Thiết kế role mẫu có hành vi idempotent

Giả sử role tên `app_config` chịu trách nhiệm quản lý một tệp cấu hình nhỏ của ứng dụng. Để thử nghiệm mà không đòi hỏi root, bài học dùng `/tmp/molecule_demo/app.conf` trên **container có thể hủy**. Đây không phải lựa chọn đường dẫn production.

Cấu trúc:

~~~text
roles/
└── app_config/
    ├── defaults/
    │   └── main.yml
    ├── tasks/
    │   └── main.yml
    └── molecule/
        └── default/
            ├── molecule.yml
            ├── requirements.yml
            ├── inventory/
            │   └── hosts.yml
            ├── create.yml
            ├── converge.yml
            ├── verify.yml
            └── destroy.yml
~~~

### 4.1. Biến đầu vào

~~~yaml
# roles/app_config/defaults/main.yml
---
app_config_path: /tmp/molecule_demo/app.conf
app_config_port: 8080
~~~

Trong một role tái sử dụng, biến public cần có tên, kiểu và mặc định rõ ràng. Khi mở rộng role, có thể thêm `meta/argument_specs.yml` để kiểm tra kiểu, khoảng cổng và ý nghĩa đầu vào.

### 4.2. Tasks với module khai báo

~~~yaml
# roles/app_config/tasks/main.yml
---
- name: Bảo đảm thư mục cấu hình tồn tại
  ansible.builtin.file:
    path: "{{ app_config_path | dirname }}"
    state: directory
    mode: "0755"

- name: Cập nhật nội dung cấu hình ứng dụng
  ansible.builtin.copy:
    content: "port={{ app_config_port }}\n"
    dest: "{{ app_config_path }}"
    mode: "0644"
~~~

Với cùng biến `app_config_path` và `app_config_port`:

- Lần đầu, `file` tạo thư mục và `copy` ghi nội dung; hai task có thể báo `changed`.
- Lần thứ hai, nếu không ai sửa tệp, `file` và `copy` không cần làm gì thêm; Ansible nên báo `ok`.
- Nếu thay `app_config_port` từ `8080` sang `9090`, `copy` **phải** báo `changed` vì desired state đã thay đổi.

Module `copy` so sánh nội dung để quyết định khi nào cần cập nhật tệp. Không dùng `shell` để `echo port=... > file` ở mỗi lần chạy, bởi cách đó ghi đè file thường xuyên và khó quan sát thay đổi.

### 4.3. Nhận xét về tính ổn định

Lựa chọn tạo tệp dưới `/tmp` phù hợp lab container nhưng không cam kết tệp tồn tại qua reboot/cleanup trên máy thật. Khi triển khai, nên dùng đường dẫn được tổ chức quy định, owner/group, ACL và quyền service tương ứng. Không đổi sang `/etc` trong lab nếu container không có quyền thích hợp.

Molecule sẽ dùng cùng role trong `converge.yml`; tránh copy lại task vào converge, vì như thế bài kiểm thử không còn kiểm tra đúng mã role được sử dụng ở production.

## 5. Xây dựng scenario Molecule

Ví dụ dưới đây sử dụng **Podman** để tạo container thử nghiệm, dựa trên cách cấu hình **ansible-native** của Molecule. Cần có Podman, Molecule, Ansible trên controller và collection `containers.podman`. Tùy version Molecule/provider/OS, có thể phải điều chỉnh cấu hình kết nối, image hoặc chuẩn bị Python trong container. Các tệp được trình bày để người học nắm được cách các bước phối hợp; trước khi chạy thực tế phải phù hợp môi trường của nhóm.

### 5.1. Cấu hình sequence

~~~yaml
# roles/app_config/molecule/default/molecule.yml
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
    - create
    - converge
    - idempotence
    - verify
    - destroy
~~~

`roles_path` hướng tới thư mục cha chứa `app_config`; biến `MOLECULE_PROJECT_DIRECTORY` là biến đặc biệt do Molecule cung cấp trong cấu hình. Sequence trên đưa `idempotence` **sau converge** và **trước verify**, giúp kiểm tra độ ổn định rồi mới xác nhận trạng thái cuối.

Lưu ý: đây là cấu hình minh họa cho một phiên bản Molecule có hỗ trợ cú pháp `ansible: cfg/executor`. Các dự án còn dùng cấu hình Molecule đời cũ với `driver`/`provisioner` cần tham khảo đúng tài liệu của version đó; không trộn hai định dạng thiếu kiểm chứng.

### 5.2. Khai báo collection phục vụ vòng đời container

~~~yaml
# roles/app_config/molecule/default/requirements.yml
---
collections:
  - name: containers.podman
~~~

Trong pipeline thực tế, nên khóa bản collection đã được kiểm thử cùng version Ansible/Molecule, ví dụ bổ sung thuộc tính `version`. Việc cài collection chỉ cấp plugin điều khiển Podman; Podman runtime phải được cài và hoạt động trên controller.

### 5.3. Inventory của môi trường thử

~~~yaml
# roles/app_config/molecule/default/inventory/hosts.yml
---
all:
  children:
    molecule:
      hosts:
        molecule-app:
          ansible_connection: containers.podman.podman
          container_image: quay.io/centos/centos:stream9
          container_command: sleep 1d
          container_privileged: false
~~~

Container là tài nguyên thử nghiệm, không phải một host production. Chọn image có runtime Python phù hợp cho các module Ansible; nếu image thực tế thiếu Python hoặc phụ thuộc của role, bổ sung trong bước build image/prepare trước converge, không thay đổi ngầm phiên bản giữa các lần thử.

### 5.4. Tạo và hủy môi trường

~~~yaml
# roles/app_config/molecule/default/create.yml
---
- name: Tạo container kiểm thử
  hosts: localhost
  gather_facts: false
  tasks:
    - name: Tạo Podman container
      containers.podman.podman_container:
        name: "{{ item }}"
        hostname: "{{ item }}"
        image: "{{ hostvars[item].container_image }}"
        command: "{{ hostvars[item].container_command }}"
        privileged: "{{ hostvars[item].container_privileged | default(false) }}"
        state: started
      loop: "{{ groups['molecule'] }}"

    - name: Đợi container có thể kết nối
      ansible.builtin.wait_for_connection:
        timeout: 30
      delegate_to: "{{ item }}"
      loop: "{{ groups['molecule'] }}"
~~~

~~~yaml
# roles/app_config/molecule/default/destroy.yml
---
- name: Xóa container thử nghiệm
  hosts: localhost
  gather_facts: false
  tasks:
    - name: Xóa Podman container
      containers.podman.podman_container:
        name: "{{ item }}"
        state: absent
      loop: "{{ groups['molecule'] }}"
~~~

`create` và `destroy` giữ môi trường kiểm thử độc lập để lần chạy lại CI có điểm xuất phát nhất quán. Không dùng container từ production làm instance Molecule. Nếu role quản lý `systemd`, network hoặc kernel settings, container đơn giản có thể không phản ánh môi trường thật; nên dùng VM hoặc container được chuẩn bị hỗ trợ systemd/privilege phù hợp, với phạm vi kiểm thử rõ ràng.

### 5.5. Converge gọi role thật

~~~yaml
# roles/app_config/molecule/default/converge.yml
---
- name: Áp dụng role app_config
  hosts: molecule
  gather_facts: false

  tasks:
    - name: Gọi role cần kiểm thử
      ansible.builtin.include_role:
        name: app_config
      vars:
        app_config_path: /tmp/molecule_demo/app.conf
        app_config_port: 8080
~~~

Ở đây `include_role` trỏ tới mã role. Không viết lại thao tác tạo file ngay trong `converge.yml`, vì như thế các lỗi trong role có thể không được phát hiện.

### 5.6. Verify kết quả một cách độc lập

~~~yaml
# roles/app_config/molecule/default/verify.yml
---
- name: Kiểm tra kết quả sau converge
  hosts: molecule
  gather_facts: false

  tasks:
    - name: Xem trạng thái file cấu hình
      ansible.builtin.stat:
        path: /tmp/molecule_demo/app.conf
      register: app_config_stat

    - name: Đọc nội dung file cấu hình
      ansible.builtin.slurp:
        src: /tmp/molecule_demo/app.conf
      register: app_config_raw

    - name: Kiểm tra file và nội dung mong đợi
      ansible.builtin.assert:
        that:
          - "app_config_stat.stat.exists"
          - "app_config_stat.stat.isreg"
          - "app_config_stat.stat.mode == '0644'"
          - "(app_config_raw.content | b64decode | trim) == 'port=8080'"
        fail_msg: "Cấu hình hoặc quyền file chưa đúng."
~~~

`stat` trả về thuộc tính tệp, `slurp` đọc nội dung dạng base64 và `assert` so với điều kiện cụ thể. `verify` không tự sửa file. Với bí mật, không dùng `slurp` rồi in nội dung giải mã ra log; chọn phép kiểm tra không phơi dữ liệu và sử dụng `no_log` khi phù hợp.

Nếu role có service, `verify` nên kiểm tra thêm trạng thái service hoặc endpoint đã sẵn sàng. Nếu role là collection role, gọi FQCN thật, ví dụ `acme.platform.app_config`, đồng thời bảo đảm collection có mặt trên controller.

## 6. Chạy thử và đọc kết quả idempotence

Từ thư mục `roles/app_config`:

~~~bash
# Tạo scenario (nếu chưa tồn tại) bằng phiên bản Molecule phù hợp
molecule init scenario default

# Sau khi cấu hình các file ở mục 5:
molecule test -s default
~~~

Lệnh khởi tạo chỉ dùng khi cần bộ khung ban đầu; **không chạy lại lên thư mục scenario đã có nội dung**. Phương án rõ hơn trong repository có quy định riêng là tạo các tệp theo cấu trúc đã thống nhất và chạy `molecule test`.

Khi scenario chạy đúng, logic thường như sau:

~~~text
create:       container thử được tạo
converge:     file và thư mục lần đầu -> changed > 0
idempotence:  áp dụng role lần nữa -> changed = 0
verify:       file đúng nội dung và mode -> PASS
destroy:      container thử được xóa
~~~

Với ví dụ này, một kết quả kỳ vọng của lần converge thứ hai:

~~~text
PLAY RECAP
molecule-app : ok=... changed=0 unreachable=0 failed=0
~~~

Các số `ok`, `skipped` khác nhau tùy version/tooling; điều cần quan tâm ở đây là `changed=0` và `failed=0` trong lần idempotence, đồng thời các assertion ở `verify` thành công.

### 6.1. Khi idempotence thất bại

Nếu Molecule báo task không idempotent, đừng bỏ qua hoặc xóa action `idempotence` ngay. Hãy đọc tên task báo changed, rồi dùng:

~~~bash
# Giữ và áp dụng trạng thái thử trước
molecule converge -s default

# Lặp lại trên cùng môi trường và đọc các task báo changed
molecule converge -s default

# Chạy bước idempotence riêng để xác nhận lỗi
molecule idempotence -s default

# Tăng thông tin chẩn đoán khi cần
molecule --debug test -s default
~~~

Một số sequence `converge` có thể thực hiện `dependency`/`create` nếu cần, nên người dùng phải xác định **instance có bị reset hay không**. So sánh hai lượt converge chỉ có ý nghĩa khi chúng sử dụng cùng môi trường và đầu vào, không bị tác nhân khác sửa trong khoảng giữa.

Ở CI, lưu log task name, recap và kết quả verify; không cần lưu toàn bộ output `-vvv` khi biến bí mật có thể xuất hiện.

## 7. Những nguyên nhân thường làm idempotence fail

| Triệu chứng | Nguyên nhân thường gặp | Cách sửa |
|---|---|---|
| Task `command` đọc trạng thái luôn báo changed | `command` mặc định xem lệnh là đã chạy/thay đổi | Dùng `changed_when: false` **nếu thực sự read-only** |
| `shell: echo ... >> file` chạy mỗi lần | Mỗi lượt nối thêm dữ liệu | Chuyển sang `lineinfile`, `blockinfile` hoặc `template` |
| `service: state: restarted` luôn changed | Restart là thao tác cưỡng bức | Dùng `started` cho desired state; restart qua handler khi cấu hình đổi |
| `template` báo changed mỗi lượt | Nội dung có timestamp, random, dữ liệu thứ tự không ổn định | Tách metadata động, dùng input ổn định và diff có kiểm soát |
| Task tạo file theo một timestamp trong tên | Đường dẫn mới mỗi lần | Dùng tên ổn định hoặc chuyển operation sang bước phát hành riêng |
| `apt` hoặc `package` báo changed | State/phiên bản hoặc tùy chọn update đang làm thay đổi hệ thống | Kiểm tra backend, cache, version pin và đầu vào |
| `lineinfile` tạo dòng trùng | Pattern `regexp` không khớp dòng đã tồn tại | Đặt regexp ổn định, đủ đặc hiệu và kiểm thử nhiều lần |
| Handler chạy lại mỗi lượt | Task notify luôn báo changed hoặc config đổi do dữ liệu động | Sửa task gây changed/notify, kiểm tra handler |
| `user` thay đổi mỗi lượt | Home/group/shell không ổn định hoặc tool khác cũng quản lý account | Thống nhất owner of state, rà soát inventory/precedence |
| Lần chạy thứ hai vừa đổi task A vừa hoàn nguyên task B | Hai task hoặc role quản lý cùng path với desired state khác nhau | Gỡ xung đột ownership và contract |
| Lúc nào cũng báo `changed=0` dù file sai | Dùng `changed_when: false` quá rộng hoặc task bị skip | Thêm `verify` độc lập; sửa logic thay vì ép recap xanh |

### 7.1. Chọn module khai báo trước lệnh thủ công

Không nên:

~~~yaml
- name: Ghi cấu hình bằng shell mỗi lần
  ansible.builtin.shell: "echo port=8080 > /tmp/molecule_demo/app.conf"
~~~

Nên:

~~~yaml
- name: Duy trì cấu hình
  ansible.builtin.copy:
    dest: /tmp/molecule_demo/app.conf
    content: "port=8080\n"
    mode: "0644"
~~~

Nếu bắt buộc gọi lệnh không có module phù hợp, có thể dùng `creates` hoặc `removes` để xác định điều kiện chạy:

~~~yaml
- name: Chỉ khởi tạo marker khi chưa tồn tại
  ansible.builtin.command:
    argv:
      - /usr/bin/touch
      - /tmp/molecule_demo/initialized
    creates: /tmp/molecule_demo/initialized
~~~

Lệnh trong ví dụ giả định thư mục đã tồn tại. `creates` giúp chặn lặp lại, nhưng không chứng minh file marker chứa đúng dữ liệu hoặc ứng dụng đã khởi tạo thành công. Với tác vụ phức tạp, nên có verification riêng và chọn module có logic desired state nếu có thể.

### 7.2. Handler làm rõ khi nào cần restart

Một mô hình đúng:

~~~yaml
- name: Render cấu hình ứng dụng
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/myapp/app.conf
    mode: "0644"
  notify: Restart myapp

- name: Bảo đảm service đang chạy
  ansible.builtin.service:
    name: myapp
    state: started
    enabled: true

# handlers/main.yml
- name: Restart myapp
  ansible.builtin.service:
    name: myapp
    state: restarted
~~~

Handler `Restart myapp` chạy khi template thay đổi và task gửi notification; lần converge thứ hai với template giữ nguyên sẽ không tự restart vì handler không được thông báo. Điều này hữu ích cho cả tính idempotent lẫn độ ổn định dịch vụ.

Nếu task có `notify` **luôn** báo changed do chạy shell, handler vẫn được gọi liên tục. Sửa nguồn changed trước, không chỉ chuyển restart vào handlers cho có hình thức.

### 7.3. Nguy cơ của dữ liệu biến động

Jinja2 template có `{{ now() }}`, UUID tạo lại mỗi lượt hoặc list không bảo đảm thứ tự có thể tạo nội dung khác ở mỗi lần render. Với cấu hình hạ tầng, hãy ưu tiên input ổn định; nếu phải ghi thời gian phát hành, lấy nó một lần từ pipeline và truyền vào như biến cố định của **lần phát hành**, thay vì tính lại ở mỗi lượt converge.

## 8. Ngoại lệ có chủ đích: khi nào được chấp nhận?

Không phải mọi hoạt động tự động hóa đều là phép cấu hình trạng thái tĩnh. Ví dụ:

- Gửi một **audit event** cho mỗi đợt phát hành để hệ thống quản trị biết hoạt động đã diễn ra.
- Kích hoạt một **migration** hoặc bước xác minh canary khi có yêu cầu phát hành mới.
- **Rotate token/credential** theo yêu cầu thay đổi bí mật; đầu ra mới là chủ đích của đợt vận hành.
- Thực hiện **restart cưỡng bức** có chủ đích trong cửa sổ bảo trì, bất kể tệp cấu hình thay đổi hay không.

Điểm quan trọng là phân loại:

| Nhóm | Ví dụ | Mong đợi ở lần converge thứ hai |
|---|---|---|
| Cấu hình trạng thái mong muốn | Đảm bảo package present, file đúng, service started | **Không changed** nếu đầu vào/trạng thái không đổi |
| Kiểm tra read-only | Lấy phiên bản, đọc health status | **Không changed**, phản ánh chính xác việc chỉ đọc |
| Hành động thay đổi theo trigger | Deploy bản mới, restart bảo trì, rotate secret theo yêu cầu | Chỉ chạy khi **trigger/điều kiện rõ ràng** |
| Sự kiện có side effect ngoài hệ thống | Gửi webhook/audit event mỗi lần release | Chấp nhận thay đổi **trong quy trình release**, nên tách khỏi converge trạng thái tĩnh |

Một tác vụ “mỗi lần chạy đều ghi thêm vào log” **không tự nhiên là ngoại lệ hợp lệ** chỉ vì người viết muốn như vậy. Phải chứng minh business requirement, phạm vi, thời điểm, bản ghi kiểm toán và tác động của việc chạy lặp.

### 8.1. Tiêu chí đánh giá ngoại lệ

Đối với từng task muốn chấp nhận không idempotent, hãy ghi rõ:

1. **Mục đích:** đầu ra nào không thể biểu diễn dưới dạng desired state thông thường?
2. **Trigger:** chạy theo phiên bản phát hành, lệnh chủ động, change request hay job nào?
3. **Phạm vi:** host nào, môi trường nào, resource nào, quyền thực thi nào?
4. **Tác động khi lặp:** retry/CI rerun có gửi trùng webhook, rotate thêm lần nữa hoặc restart quá nhiều không?
5. **Kiểm chứng:** điều kiện nào chứng minh hoạt động thành công, không chỉ dựa trên `changed`?
6. **Bảo mật:** có dùng mật khẩu/token, cần Vault/secret manager và `no_log` ở đâu?
7. **Phê duyệt và rollback:** cách vận hành nếu hành động có thể gián đoạn dịch vụ hoặc không thể hoàn tác?

**Quy tắc ưu tiên:** chuyển thao tác có side effect sang action/playbook riêng cho deploy/maintenance. Giữ phần converge của role càng gần desired state càng tốt.

### 8.2. Mẫu thiết kế sử dụng cờ kích hoạt

Ví dụ, việc phát sự kiện audit chỉ xảy ra khi người điều phối bật biến `app_deploy_emit_event`:

~~~yaml
# Đoạn minh họa trong playbook phát hành, không nằm trong role app_config.
- name: Gửi audit event của đợt triển khai khi được yêu cầu
  ansible.builtin.uri:
    url: "{{ app_deploy_audit_url }}"
    method: POST
    body_format: json
    body:
      deployment_id: "{{ app_deploy_id }}"
      environment: "{{ app_deploy_environment }}"
    status_code:
      - 200
      - 201
      - 202
      - 204
  delegate_to: localhost
  run_once: true
  when: app_deploy_emit_event | default(false) | bool
  no_log: true
~~~

Ví dụ cần endpoint audit thật, credential phù hợp và cơ chế chống gửi trùng dựa trên `deployment_id` hoặc idempotency key do hệ thống nhận hỗ trợ. Không chạy đoạn này trong bài lab mặc định. Khi xử lý POST, API ngoài có thể nhận sự kiện nhưng mạng làm client timeout; retry vô điều kiện có thể tạo duplicate. Cần thỏa thuận tính chất của API nhận trước khi tự retry.

Ở đây **ngoại lệ được cách ly bằng ngữ cảnh phát hành và trigger**, nên kiểm thử idempotence của role cấu hình không phải chịu trách nhiệm cho hành vi phát sự kiện.

### 8.3. Có nên dùng tag `molecule-idempotence-notest`?

Một số cấu hình Molecule truyền thống dùng tag `molecule-idempotence-notest` để bỏ qua task **chỉ trong action idempotence**. Ví dụ trong các phiên bản và cấu hình có hỗ trợ:

~~~yaml
- name: Gửi tín hiệu có chủ đích tại bước phát hành
  ansible.builtin.debug:
    msg: "Ví dụ vị trí của task side effect"
  tags:
    - molecule-idempotence-notest
~~~

**Đây chỉ là ví dụ cách gắn tag**, không phải một ngoại lệ đã được kiểm thử: `debug` không gây thay đổi. Tài liệu Molecule mô tả xử lý tag này trong phần provisioner của cấu hình *pre ansible-native*. Với phiên bản ansible-native hoặc plugin/provider khác, **phải xác minh cơ chế tag thực sự được áp dụng**, tránh dựa vào suy đoán. Cách đáng tin cậy hơn là đặt side effect ra khỏi converge và cấu hình action/sequence riêng.

Không dùng `molecule-idempotence-notest` lên task quản lý package, template, user hay service chỉ để làm màu xanh cho pipeline. Điều đó che giấu drift hoặc restart không cần thiết và làm mất ý nghĩa kiểm thử.

## 9. Kiểm thử ngoại lệ riêng, thay vì bỏ hết kiểm tra

Khi có một hành động phát hành không idempotent, nên có **kịch bản riêng** cho hành vi đó:

~~~mermaid
flowchart TD
    A["Scenario cấu hình"] --> B["converge role"]
    B --> C["idempotence: changed=0"]
    C --> D["verify: trạng thái file/service"]
    E["Scenario phát hành"] --> F["Gửi trigger có chủ đích"]
    F --> G["Kiểm tra một sự kiện được ghi nhận"]
    G --> H["Kiểm tra retry và quyền xử lý"]
~~~

Một sequence có thể thêm `side_effect` và `verify` cho tác vụ đặc biệt:

~~~yaml
# Cấu hình sequence minh họa, cần có side_effect.yml phù hợp.
scenario:
  test_sequence:
    - create
    - converge
    - idempotence
    - verify
    - side_effect
    - verify
    - destroy
~~~

Việc kiểm thử side effect phải tạo môi trường mô phỏng hoặc endpoint an toàn, tránh gửi sự kiện thật đến production. Nếu bước `side_effect` làm thay đổi trạng thái cấu hình, đừng giả định `verify` sau đó có cùng assertion như trước; có thể cần verify theo giai đoạn hoặc chạy converge lại để xem role có phục hồi desired state không.

Với thao tác rotate credential, kiểm thử có thể xác minh credential mới hoạt động, credential cũ không còn được chấp nhận theo yêu cầu và hệ thống dùng secret mới; cần dùng giá trị giả trong môi trường thử, không đưa secret vào log Molecule. Với migration DB, kiểm thử phải xác minh version schema, khả năng chạy lại/retry và cơ chế rollback hoặc forward fix nếu áp dụng.

### Bảng quyết định khi Molecule báo changed

| Task đang báo changed lần hai | Hành động phù hợp | Điều không nên làm |
|---|---|---|
| `command` chỉ đọc | `changed_when: false` | Chấp nhận fail rồi tắt cả bước kiểm tra |
| `template` có nội dung không đổi theo business nhưng output khác | Sửa đầu vào không ổn định | Giấu bằng `changed_when: false` |
| Service restart vô điều kiện | Dùng `started` và handler theo thay đổi thật | Luôn bỏ qua restart trong test mà production vẫn chạy |
| Tác vụ migration theo release version | Tách workflow hoặc gắn guard theo version | Chạy migration vào mọi converge |
| Audit event được định nghĩa phải gửi theo release | Trigger riêng, test side effect và duplicate | Đánh dấu pass idempotence mà không kiểm thử event |
| Rotation credential theo yêu cầu | Job riêng, verify và kiểm soát bí mật | Rotate vô điều kiện trong role cấu hình |
| Drift do người hoặc công cụ khác tạo giữa hai lần chạy | Xác định nguồn drift và ổn định fixture | Coi mọi changed là lỗi role |

## 10. Thiết kế nhiều scenario để tránh kết luận sai

Một role chạy được ở container thử nghiệm chưa chắc phù hợp ở mọi máy Linux/Windows hoặc môi trường cloud. Khi role được triển khai trên nhiều host, có thể cần nhiều scenario cho các điều kiện đầu vào khác nhau:

| Scenario | Điều kiện | Điều cần chứng minh |
|---|---|---|
| `default` | Cấu hình mặc định | Lần hai `changed=0`, nội dung/mode đúng |
| `custom_port` | Cổng custom qua vars | Desired state đúng, lần hai không đổi |
| `missing_input` | Bỏ biến bắt buộc trong role khác | Role báo lỗi đầu vào sớm, không tạo side effect |
| `service_enabled` | Có systemd và service thật | Handler chỉ restart khi cấu hình thực sự đổi |
| `intentional_event` | Trigger audit theo release | Sự kiện gửi đúng số lần, retry an toàn |
| `drift_repair` | Sau converge sửa tệp rồi chạy lại | Role sửa drift, lần kế tiếp ổn định |

**Không yêu cầu mọi scenario dùng chung tài nguyên.** Môi trường thử riêng giúp loại ảnh hưởng chéo. Nếu bật cơ chế shared state, phải xác định action tạo/hủy dùng chung và chuẩn bị dữ liệu để scenario sau không nhận drift ngoài ý muốn.

### 10.1. Kiểm thử sửa drift

Một bài thử có giá trị hơn kiểm tra “chạy hai lần” đơn thuần là:

1. Converge với `app_config_port: 8080`, xác nhận file chứa `port=8080`.
2. Converge lần hai, yêu cầu `changed=0`.
3. Trong môi trường thử, cố tình sửa file thành `port=9999` để mô phỏng drift.
4. Converge lại, yêu cầu task `copy` báo changed và khôi phục `port=8080`.
5. Converge thêm lần nữa, yêu cầu `changed=0`.
6. Verify file chính xác và quyền `0644`.

**Bước 4 báo changed là đúng** vì trạng thái đầu vào của lần đó đã bị sửa. Quan sát cả khôi phục drift lẫn tính ổn định sau khôi phục chứng minh vai trò của role rõ hơn một chỉ số đơn lẻ.

### 10.2. Test thay đổi biến mong muốn

Nếu biến `app_config_port` đổi sang `9090`, chạy lại role **phải có thay đổi** ở file cấu hình. Sau khi đạt trạng thái mới, chạy tiếp với cùng input 9090 phải trở về `changed=0`. Đây là thay đổi hợp lệ do **đầu vào mới**, không phải lỗi idempotence.

Khi xây dựng scenario, hãy chốt data đầu vào cho từng lượt. Nếu biến đến từ inventory/host_vars hoặc extra vars thay đổi liên tục, kết quả idempotence không còn so sánh cùng điều kiện.

## 11. Tích hợp Molecule vào CI và quy trình quản lý thay đổi

Với role được chia sẻ trong nhiều playbook hoặc collection, có thể tổ chức pipeline như sau:

~~~text
Commit / Pull Request
    |
    +--> ansible-lint / syntax check
    |
    +--> molecule test: default
    |       create -> converge -> idempotence -> verify -> destroy
    |
    +--> molecule test: custom_port
    |
    +--> Kiểm tra đóng gói collection (nếu role thuộc collection)
    |
    +--> Review kết quả và cho phép rollout canary
            |
            +--> --check --diff trên inventory thật (khi module hỗ trợ)
            |
            +--> Áp dụng với --limit một host
            |
            +--> Giám sát rồi mở rộng có kiểm soát
~~~

### 11.1. Yêu cầu với CI

- **Môi trường tái lập:** khóa phiên bản `ansible-core`, Molecule, collection, runtime Podman/VM và Python dependencies.
- **Không dùng tài nguyên production làm lab:** scenario tạo tài nguyên có thể xóa và chỉ nằm trong phạm vi thử.
- **Không để secret trong logs:** dùng Vault/secret manager, giới hạn độ chi tiết của output và `no_log` khi phù hợp.
- **Thu gom bằng chứng:** lưu kết quả `molecule test`, tên task fail, assertion và recap; tránh lưu plaintext đã giải mã.
- **Bảo đảm cleanup:** dọn container/VM ở bước phù hợp, kể cả khi một action thất bại; kiểm soát tài nguyên rò rỉ.
- **Fail có ý nghĩa:** nếu idempotence fail, điều tra. Nếu ngoại lệ được chấp nhận, mô tả rõ sự kiện, scenario riêng, reviewer và nơi kiểm chứng.

### 11.2. Idempotence trong Molecule so với `--check --diff`

| Cơ chế | Mục tiêu | Giới hạn |
|---|---|---|
| `molecule idempotence` | Kiểm tra báo cáo changed khi áp dụng lại trên môi trường thử | Dựa vào Ansible changed; test environment có thể khác production |
| `molecule verify` | Xác nhận kết quả mong muốn | Chỉ kiểm tra những assertion bạn đã viết |
| `ansible-playbook --check` | Mô phỏng thay đổi trên inventory được chọn | Không phải module nào cũng hỗ trợ check mode đầy đủ |
| `--diff` | Xem chênh lệch nội dung mà module hỗ trợ | Có thể lộ bí mật, không bao quát mọi thay đổi |
| Canary rollout | Xác minh hành vi trong môi trường gần thực | Có ảnh hưởng thật, cần phạm vi và giám sát |

Molecule đặc biệt hữu ích để bắt lỗi role trước khi thay đổi host thật; `--check` hữu ích cho bước xem trước khi kết nối tới inventory. Chúng bổ sung cho nhau, không thay thế kiểm chứng ở canary và theo dõi thực tế.

## 12. Bài tập thực hành

**Bối cảnh:** Role `app_config` có hai task tạo thư mục và tệp `port=8080`. Một thành viên sau đó thêm lệnh `date` vào role để kiểm tra giờ hệ thống; thành viên khác thêm task restart dịch vụ ở mọi lần chạy. Pipeline Molecule bắt đầu báo lỗi idempotence.

### Nhiệm vụ

1. Tạo role `app_config` theo mục 4 và scenario `default` có `converge`, `idempotence`, `verify`.
2. Chạy `molecule test -s default`; quan sát task nào báo changed ở lần đầu và yêu cầu lần hai `changed=0`.
3. Thêm task `ansible.builtin.command: date` để minh họa read-only command báo changed mặc định. Xác nhận Molecule idempotence fail; sửa `changed_when: false` và giải thích vì sao đúng.
4. Thay `copy` bằng `shell` ghi đè file mỗi lượt và quan sát thay đổi/báo changed; chuyển về module khai báo để sửa nguyên nhân.
5. Giả sử role thực sự quản lý một service: so sánh `state: restarted` trực tiếp với `state: started` cộng handler khi template thay đổi.
6. Viết thêm assertion kiểm tra mode và nội dung tệp sau converge; chứng minh rằng `changed=0` không thay thế được `verify`.
7. Đổi biến `app_config_port` sang `9090`. Giải thích vì sao lần đầu sau khi đổi biến được phép changed nhưng lần sau phải ổn định.
8. Mô phỏng drift bằng cách sửa file thành `port=9999` trong lab; kiểm tra role phục hồi `port=8080` và ổn định sau khi sửa.
9. Thiết kế một yêu cầu gửi audit event **mỗi đợt phát hành**, tách nó khỏi role cấu hình, xác định trigger, idempotency key và cách test retry.
10. Viết một bản đánh giá ngoại lệ gồm mục đích, người phê duyệt, tài nguyên ảnh hưởng, điều kiện kích hoạt, quan sát, rollback và yêu cầu bảo vệ credential.
11. Mô tả cách đưa hai scenario vào CI để kiểm thử trước khi chạy `--check --diff` và rollout canary.

### Câu hỏi tự kiểm tra

- Vì sao một task `command` read-only vẫn có thể làm Molecule idempotence fail?
- Vì sao không nên gắn `changed_when: false` lên mọi task?
- Một role có `changed=0` nhưng tệp cấu hình sai thì có được xem là đã test thành công không?
- Tại sao `state: started` thích hợp cho desired state, còn `state: restarted` thường nên chạy qua handler hoặc trigger rõ ràng?
- Khi nào một task changed ở lần thứ hai có thể là hành vi **đúng**?
- Điều gì giúp phân biệt ngoại lệ có chủ đích với việc bỏ qua một lỗi?
- Vì sao kiểm thử Molecule không thay thế một lần chạy thật trong môi trường canary?

**Tiêu chí đạt:** Scenario có bước idempotence và verify hoạt động; bạn phân biệt changed thật với changed báo sai; sửa được ít nhất hai nguồn thay đổi lặp; xác minh được drift repair và thay đổi input; ngoại lệ được mô tả có trigger, phạm vi và bài kiểm thử riêng.

## 13. Kết luận và nguồn tham khảo

**Idempotence là hợp đồng trạng thái của automation.** Với cùng input và trạng thái đã hội tụ, role quản lý cấu hình phải chạy lại mà không làm thay đổi hệ thống. Molecule kiểm tra điều này bằng cách chạy lại converge và yêu cầu các task không còn báo `changed`. Nhưng một kết quả `changed=0` chưa chứng minh role làm đúng việc; cần kết hợp `verify` và kiểm thử sửa drift.

Với hoạt động **có chủ đích** như phát sự kiện deployment, migration, restart bảo trì hoặc rotate secret, hãy tách action khỏi converge thông thường, định nghĩa trigger và cách xác minh kết quả, đồng thời kiểm soát bảo mật, retry và tác động lên nhiều host. Không dùng ngoại lệ làm nơi che giấu task cấu hình chưa idempotent.

**Tài liệu chính thức để đối chiếu phiên bản Molecule đang dùng:**

- [Molecule — Test a role](https://docs.ansible.com/projects/molecule/getting-started-roles/): cấu trúc scenario, các action và mẫu Podman.
- [Molecule — Workflow Reference](https://docs.ansible.com/projects/molecule/workflow/): ý nghĩa `converge`, `idempotence`, `verify` và sequence.
- [Molecule — Configuration](https://docs.ansible.com/projects/molecule/configuration/): cấu hình scenario và mô tả tag trong provisioner cũ.
- [Molecule — FAQ](https://docs.ansible.com/projects/molecule/faq/): cách phân tích lỗi idempotence theo báo cáo thay đổi của Ansible.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html): ý nghĩa của `changed_when` và `failed_when`.

