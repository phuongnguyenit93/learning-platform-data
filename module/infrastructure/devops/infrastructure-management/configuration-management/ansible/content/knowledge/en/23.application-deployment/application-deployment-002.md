# Cài đặt JDK và chuẩn bị tài khoản chạy ứng dụng Java

> **Chương:** Triển khai ứng dụng  
> **Phạm vi module:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — tự động hóa cấu hình hạ tầng bằng Ansible từ inventory, kết nối, playbook, module, biến Jinja2 đến roles, collections, Vault, kiểm tra thay đổi và vận hành nhất quán trên nhiều máy.

## 1. Bài toán: máy chủ cần sẵn sàng những gì trước khi triển khai Java?

Giả sử nhóm vận hành một ứng dụng Java dạng JAR trên hai máy Linux. Việc sao chép `app.jar` và khởi động `java -jar app.jar` chỉ thành công và an toàn khi máy đích đã đáp ứng các điều kiện cơ bản:

1. Có phiên bản Java tương thích với ứng dụng, được cài từ nguồn gói tin cậy.
2. Các lệnh `java` và (khi cần phát triển/biên dịch trên máy) `javac` hoạt động ở phiên bản dự kiến.
3. Có **tài khoản dịch vụ riêng**, chẳng hạn `javaapp`, để tiến trình ứng dụng chạy với quyền tối thiểu.
4. Có nhóm và các thư mục triển khai, cấu hình, dữ liệu với quyền sở hữu rõ ràng.
5. Playbook có thể chạy lặp lại trên nhiều host mà không tạo user hoặc sửa quyền vô cớ.
6. Người vận hành có thể kiểm tra trước, xác nhận kết quả và biết điều kiện nào chưa đạt.

Mục tiêu bài này là **chuẩn bị nền tảng chạy Java bằng Ansible**, không phải hoàn thiện pipeline build, phân phối JAR hay khởi động ứng dụng. Các bước sau sẽ có một “hợp đồng bàn giao” rõ ràng để tác vụ triển khai JAR và tạo dịch vụ systemd tiếp tục dựa vào.

### Kết quả học tập

Sau bài học, bạn có thể:

- Phân biệt JDK với JRE, chọn gói Java theo hệ điều hành và xác nhận phiên bản thực tế.
- Tổ chức inventory/biến Ansible để áp dụng một playbook cho nhiều máy chủ.
- Dùng module `package`, `group`, `user`, `file` và `command` theo cách có thể chạy lại.
- Tách quyền của tài khoản SSH thực hiện automation khỏi quyền của tiến trình Java.
- Thiết kế vị trí và quyền truy cập của artifact, tệp cấu hình, dữ liệu có thể ghi.
- Phát hiện rủi ro khi có nhiều JDK, thiếu repository, dùng user cũ hoặc cấu hình sai quyền.
- Kiểm chứng kết quả bằng `--check`, `--diff`, lệnh kiểm tra thực tế và triển khai theo đợt.

## 2. Chọn JDK và phiên bản phù hợp

### 2.1. JDK khác JRE như thế nào?

- **JRE (Java Runtime Environment):** thành phần để thực thi ứng dụng Java. Trong các bản phát hành Java hiện đại, runtime có thể được cung cấp trực tiếp cùng JDK hoặc qua gói runtime riêng.
- **JDK (Java Development Kit):** gồm runtime và các công cụ như `javac`, `jar`, `jcmd`, `jstack` tùy nhà cung cấp. JDK hữu ích cho kiểm tra/chẩn đoán và bắt buộc nếu máy thực sự cần biên dịch.
- **Bản phân phối JDK:** OpenJDK từ repository hệ điều hành, các bản build của nhà cung cấp khác, hoặc artifact nội bộ. Mỗi lựa chọn có cách cài đặt, cập nhật và hỗ trợ riêng.

Trong bài, ta dùng **OpenJDK 17** làm ví dụ học tập. Không suy luận rằng mọi ứng dụng đều phải chạy 17: nhóm cần dựa vào yêu cầu build, dependency, kiểm thử tương thích và chính sách hỗ trợ của ứng dụng để chọn phiên bản phù hợp.

| Hệ điều hành ví dụ | Gói cài JDK 17 | Kiểu trình quản lý gói | Lưu ý |
|---|---|---|---|
| Ubuntu 22.04/24.04 | `openjdk-17-jdk` | APT | Repo cần truy cập được, có thể cần refresh cache |
| Red Hat Enterprise Linux 9 | `java-17-openjdk-devel` | DNF | Repo gói tương ứng phải được bật và có quyền truy cập |
| Distro khác | **Chưa xác định** | Phụ thuộc distro | Phải kiểm thử và khai báo ánh xạ riêng |

Tên gói khác nhau không có nghĩa cách gọi trình chạy Java từ playbook phải khác. Trên hai nền tảng minh họa, cài đặt qua package manager thường tạo các đường dẫn thực thi được quản lý như `/usr/bin/java` và `/usr/bin/javac`. Dù vậy, **có nhiều phiên bản Java cùng cài đặt** thì các đường dẫn này có thể trỏ đến phiên bản khác thông qua cơ chế alternatives.

### 2.2. Điều cần quyết định trước khi cài

| Câu hỏi | Quyết định trong ví dụ |
|---|---|
| Cần runtime hay JDK đầy đủ? | Cài JDK 17 để có cả `java` và `javac` |
| Cài từ đâu? | Repository hệ điều hành đã được quản trị |
| Khóa chính xác bản cập nhật nhỏ? | **Chưa khóa**: `state: present` cài bản có sẵn từ repo |
| Có hỗ trợ mọi Linux không? | Chỉ mô tả Ubuntu và RHEL đã khai báo |
| Có chủ động thay `alternatives` trên host không? | Không; kiểm tra phiên bản đang được chọn rồi xử lý riêng nếu lệch |
| Có đặt `JAVA_HOME` toàn hệ thống không? | Chưa; chỉ cấu hình cho ứng dụng/công cụ thật sự yêu cầu |

Điều này tách hai mục tiêu: **cài gói Java 17** và **xác minh lệnh `java` thực sự chạy Java 17**. Chúng không đồng nghĩa trên máy có nhiều JDK.

## 3. Tài khoản chạy ứng dụng phải khác tài khoản triển khai

Ansible kết nối vào máy qua SSH với tài khoản do inventory/connection quyết định, ví dụ `ansible_user=automation`. Tài khoản ấy có thể được ủy quyền `sudo`; playbook sử dụng `become: true` khi cài gói, tạo user và thiết lập thư mục hệ thống.

Tuy nhiên, tiến trình Java nên chạy bằng **tài khoản dịch vụ không đặc quyền** như `javaapp`:

~~~mermaid
flowchart TD
    A["Ansible controller"] -->|"SSH: automation"| B["Máy Linux được quản lý"]
    B -->|"become: true cho tác vụ quản trị"| C["root: cài JDK, tạo user, cấp quyền"]
    C --> D["root sở hữu JAR và cấu hình"]
    C --> E["javaapp sở hữu thư mục dữ liệu"]
    F["systemd khi triển khai ứng dụng"] -->|"User=javaapp"| G["Tiến trình Java"]
    G -->|"Đọc"| D
    G -->|"Đọc/ghi"| E
~~~

Phân tách này giảm thiểu tác động nếu ứng dụng có lỗi bảo mật: tiến trình Java không cần quyền cài package, thay unit systemd hay sửa chính file JAR của mình.

### 3.1. Thiết kế tài khoản `javaapp`

| Thuộc tính | Thiết lập trong bài | Lý do |
|---|---|---|
| User | `javaapp` | Dành riêng cho tiến trình ứng dụng |
| Group chính | `javaapp` | Gom quyền truy cập tệp/directory |
| System account | `system: true` | Nhận danh tính hệ thống theo chính sách distro |
| Home | `/var/lib/javaapp` | Trùng nơi lưu state của ứng dụng |
| Tạo home tự động | `create_home: false` | Ta tự quản lý chính xác quyền thư mục |
| Login shell | `nologin` của từng distro | Không dành cho phiên đăng nhập tương tác |
| Password | `password_lock: true` | Khóa xác thực bằng mật khẩu local trên Linux |

**Giới hạn cần hiểu:** dùng shell `nologin` và khóa password **không phải là cơ chế sandbox tuyệt đối**. Đường truy cập bằng key, cấu hình SSH/PAM/sudo, quyền kernel, namespace và chính sách dịch vụ vẫn cần được quản lý. Ansible cũng không biến một user đã tồn tại thành “system UID” mới chỉ bằng cách đặt `system: true`; nếu máy có user `javaapp` từ trước, phải kiểm tra trạng thái và nguồn sở hữu trước khi thay đổi.

Không nên dùng `become_user: javaapp` cho mọi task cài đặt. Việc cài gói, tạo user và ghi vào `/etc` đòi hỏi quyền quản trị; khi cần xác nhận quyền chạy của ứng dụng mới chuyển ngữ cảnh sang `javaapp`.

### 3.2. Quy ước thư mục

| Đường dẫn | Owner:group | Mode | Ứng dụng cần làm gì? |
|---|---|---|---|
| `/opt/javaapp` | `root:javaapp` | `0750` | Đọc/chạy artifact, không tự sửa |
| `/etc/javaapp` | `root:javaapp` | `0750` | Đọc cấu hình được cấp quyền, không sửa |
| `/var/lib/javaapp` | `javaapp:javaapp` | `0750` | Ghi dữ liệu, cache, state có kiểm soát |
| `/var/log/javaapp` (nếu ghi log tệp) | `javaapp:javaapp` | `0750` | Ghi log khi có thiết kế log file |

`root:javaapp` với `0750` nghĩa là root có quyền đọc/ghi/thực thi trên thư mục; thành viên nhóm `javaapp` có thể đọc và đi vào thư mục nhưng không ghi. Bản thân file JAR nên có quyền đọc cho nhóm, ví dụ `root:javaapp`, `0640`. Phải đảm bảo toàn bộ thư mục cha cho phép traverse phù hợp; chỉ sửa quyền file cuối không khắc phục được thư mục cha bị chặn.

Trong ví dụ thực hành, ta tạo ba thư mục đầu. Thư mục log chỉ cần khi quyết định dùng log file; ứng dụng ghi vào stdout/stderr và để systemd/journald thu thập thì có thể không cần `/var/log/javaapp`.

## 4. Cấu trúc dự án và inventory dùng trong bài

Tạo một project mẫu:

~~~text
java-infra/
├── inventory/
│   ├── hosts.yml
│   └── group_vars/
│       └── java_nodes.yml
└── playbooks/
    └── prepare-java.yml
~~~

Inventory định nghĩa nhóm máy được phép quản lý:

~~~yaml
# inventory/hosts.yml
---
all:
  children:
    java_nodes:
      hosts:
        java-canary.example.net:
        java-prod-01.example.net:
        java-prod-02.example.net:
~~~

**Các hostname chỉ để minh họa.** Trong môi trường thật, inventory phải dùng đúng hostname/IP, nguồn SSH và chính sách xác thực đã được tổ chức thiết lập.

Đặt biến dự án trong `inventory/group_vars/java_nodes.yml`:

~~~yaml
# inventory/group_vars/java_nodes.yml
---
java_app_user: "javaapp"
java_app_group: "javaapp"
java_app_home: "/var/lib/javaapp"
java_app_install_dir: "/opt/javaapp"
java_app_config_dir: "/etc/javaapp"
java_app_state_dir: "/var/lib/javaapp"
~~~

Biến `java_app_*` là giao diện triển khai dành cho playbook. Tên có tiền tố rõ ràng để không xung đột với biến chung như `user`, `home` hoặc `group`. Chưa có mật khẩu DB, token hay khóa API nào trong nhóm biến này; nếu các biến bí mật xuất hiện về sau, chúng nên được cấp bằng Ansible Vault hoặc một hệ thống quản lý bí mật tương đương.

**Tại sao không lưu tên package JDK trực tiếp trong `group_vars`?** Trong ví dụ, chúng phụ thuộc nền tảng hệ điều hành, nên ánh xạ package được đặt ở playbook. Dự án lớn có thể chuyển phần đó sang defaults/vars của role và công bố contract phù hợp, tránh phải sửa hàng loạt inventory khi đổi phiên bản JDK.

## 5. Playbook hoàn chỉnh: cài JDK, tạo user và thư mục

Đây là playbook tự chứa dành cho **Ubuntu 22.04/24.04 và RHEL 9**. Ta chủ động kiểm tra distro thay vì âm thầm chọn gói gần đúng trên những nền tảng khác.

~~~yaml
# playbooks/prepare-java.yml
---
- name: Chuẩn bị nền tảng cho ứng dụng Java
  hosts: java_nodes
  gather_facts: true
  become: true

  vars:
    jdk_package_by_distribution:
      Ubuntu: openjdk-17-jdk
      RedHat: java-17-openjdk-devel

    nologin_shell_by_distribution:
      Ubuntu: /usr/sbin/nologin
      RedHat: /sbin/nologin

  pre_tasks:
    - name: Chỉ nhận các distro đã thử nghiệm trong ví dụ
      ansible.builtin.assert:
        that:
          - >-
            (ansible_facts['distribution'] == 'Ubuntu'
             and ansible_facts['distribution_version'] in ['22.04', '24.04'])
            or
            (ansible_facts['distribution'] == 'RedHat'
             and ansible_facts['distribution_major_version'] == '9')
        fail_msg: >-
          Ví dụ chỉ khai báo gói JDK và shell cho Ubuntu
          22.04/24.04 và RHEL 9; hãy bổ sung mapping và kiểm thử
          nếu cần hỗ trợ hệ điều hành khác.

    - name: Kiểm tra shell dành cho service account tồn tại
      ansible.builtin.stat:
        path: "{{ nologin_shell_by_distribution[ansible_facts['distribution']] }}"
      register: java_nologin_shell

    - name: Chặn lỗi khi đường dẫn nologin sai
      ansible.builtin.assert:
        that:
          - java_nologin_shell.stat.exists
          - java_nologin_shell.stat.isreg
        fail_msg: "Không tìm thấy nologin shell phù hợp trên máy đích."

  tasks:
    - name: Cài OpenJDK 17 theo distro
      ansible.builtin.package:
        name: "{{ jdk_package_by_distribution[ansible_facts['distribution']] }}"
        state: present

    - name: Tạo nhóm riêng của ứng dụng
      ansible.builtin.group:
        name: "{{ java_app_group }}"
        system: true
        state: present

    - name: Tạo tài khoản dịch vụ Java không đăng nhập
      ansible.builtin.user:
        name: "{{ java_app_user }}"
        group: "{{ java_app_group }}"
        system: true
        create_home: false
        home: "{{ java_app_home }}"
        shell: "{{ nologin_shell_by_distribution[ansible_facts['distribution']] }}"
        password_lock: true
        state: present

    - name: Chuẩn bị thư mục cài đặt, cấu hình và dữ liệu
      ansible.builtin.file:
        path: "{{ item.path }}"
        state: directory
        owner: "{{ item.owner }}"
        group: "{{ item.group }}"
        mode: "{{ item.mode }}"
      loop:
        - path: "{{ java_app_install_dir }}"
          owner: root
          group: "{{ java_app_group }}"
          mode: "0750"
        - path: "{{ java_app_config_dir }}"
          owner: root
          group: "{{ java_app_group }}"
          mode: "0750"
        - path: "{{ java_app_state_dir }}"
          owner: "{{ java_app_user }}"
          group: "{{ java_app_group }}"
          mode: "0750"

    - name: Xác nhận đường dẫn Java đang được chọn
      ansible.builtin.command: /usr/bin/java -version
      register: java_version_result
      changed_when: false
      when: not ansible_check_mode

    - name: Xác nhận có trình biên dịch javac
      ansible.builtin.command: /usr/bin/javac -version
      register: javac_version_result
      changed_when: false
      when: not ansible_check_mode

    - name: Bảo đảm cả java và javac đang dùng Java 17
      ansible.builtin.assert:
        that:
          - >-
            (java_version_result.stdout ~ java_version_result.stderr)
            is search('version "17[.]')
          - >-
            (javac_version_result.stdout ~ javac_version_result.stderr)
            is search('javac 17[.]')
        fail_msg: >-
          JDK 17 đã được yêu cầu cài, nhưng java/javac hiện hành
          không cho thấy phiên bản 17. Kiểm tra cấu hình alternatives.
      when: not ansible_check_mode

    - name: Xác nhận javaapp ghi được vào thư mục dữ liệu
      ansible.builtin.command:
        argv:
          - /usr/bin/test
          - -w
          - "{{ java_app_state_dir }}"
      become_user: "{{ java_app_user }}"
      changed_when: false
      when: not ansible_check_mode
~~~

### 5.1. Giải thích luồng chạy

~~~mermaid
flowchart TD
    A["SSH tới nhóm java_nodes"] --> B["Thu thập facts của host"]
    B --> C{"Distro/version được hỗ trợ?"}
    C -->|Không| X["Báo lỗi trước khi sửa máy"]
    C -->|Có| D["Kiểm tra nologin shell"]
    D --> E["Cài JDK 17"]
    E --> F["Tạo group và user javaapp"]
    F --> G["Tạo thư mục với ownership/mode"]
    G --> H{"Chạy check mode?"}
    H -->|Có| I["Bỏ qua lệnh kiểm chứng không mô phỏng được"]
    H -->|Không| J["Kiểm tra java, javac và quyền ghi"]
    J --> K["Máy sẵn sàng cho bước triển khai JAR"]
~~~

Cơ chế cần nắm:

- `gather_facts: true` cung cấp `ansible_facts['distribution']` và phiên bản distro để quyết định gói và shell. Nếu đã tắt gather facts từ play bên ngoài, mapping này sẽ không hoạt động.
- `become: true` cho phép quản lý gói hệ thống và user. Nó yêu cầu quyền nâng đặc quyền hợp lệ trên host, thường là sudo.
- `ansible.builtin.assert` chạy trước thay đổi, nên máy không nằm trong phạm vi hỗ trợ không bị cài nhầm package.
- `ansible.builtin.package` dùng backend package manager mà Ansible nhận diện; module này có tính khai báo, và `state: present` tránh cài lại một gói đang có.
- `group` được tạo **trước** `user` để user nhận đúng group chính.
- `user` với `system: true` tạo service account; `password_lock: true` áp dụng cho Linux. Phải xem xét riêng nếu `javaapp` đã được tạo từ trước với thuộc tính khác.
- `file` bảo đảm thư mục tồn tại và quản lý owner/group/mode theo cấu hình yêu cầu.
- Các `command` dùng để **kiểm tra**, nên `changed_when: false`. Chúng được bỏ qua ở check mode vì môi trường chưa chắc đã có package sau khi mô phỏng cài.
- Test quyền chạy dưới `become_user: javaapp` chỉ cần tài khoản này có thể truy cập thư mục state; nó không làm thay đổi người dùng SSH ban đầu của play.

### 5.2. Vì sao không gọi `shell: "apt install …"` hoặc `useradd` trực tiếp?

Các lệnh shell thường làm Ansible khó biết trạng thái hiện tại. Ví dụ, chạy lại `useradd javaapp` trên user đã tồn tại sẽ báo lỗi, trong khi module `user` với `state: present` sẽ kiểm tra và duy trì trạng thái mong muốn. Module `package`, `group`, `user` và `file` giúp nhiệm vụ **idempotent** hơn và cho kết quả `changed` để vận hành dễ quan sát.

Idempotence không có nghĩa một task vĩnh viễn không đổi hệ thống. Nếu owner hoặc mode bị sửa ngoài Ansible, lần chạy kế tiếp sẽ đưa chúng về trạng thái khai báo; đó là thay đổi có chủ đích và cần được review.

## 6. Kiểm chứng JDK sau khi cài

### 6.1. `java -version` khác `javac -version`

Trên host đã chuẩn bị:

~~~bash
java -version
javac -version
readlink -f /usr/bin/java
readlink -f /usr/bin/javac
~~~

Đầu ra minh họa:

~~~text
openjdk version "17.0.x" ...
OpenJDK Runtime Environment ...
OpenJDK 64-Bit Server VM ...

javac 17.0.x
~~~

Dòng `17.0.x` chỉ là ký hiệu minh họa, không phải một bản phát hành Java thật. Trên nhiều JDK, `java -version` ghi thông tin vào **stderr**, còn `javac -version` ghi vào stdout; ví dụ Ansible ghép hai luồng để kiểm tra.

**Lưu ý về nhiều phiên bản Java:** cài `openjdk-17-jdk` không nhất thiết chuyển `/usr/bin/java` từ Java 11 hoặc 21 sang 17. Cơ chế `update-alternatives` trên Ubuntu hoặc `alternatives` trên RHEL có thể đang chọn phiên bản khác. Hãy quyết định rõ có nên đổi mặc định **toàn máy** hay để dịch vụ dùng đường dẫn tuyệt đối của một JDK cụ thể; không tự đổi mặc định chung nếu host còn các ứng dụng Java khác.

### 6.2. Có cần `JAVA_HOME`?

Nhiều công cụ build như Maven/Gradle, script hoặc ứng dụng cần `JAVA_HOME`. Trong khi đó, lệnh systemd dạng:

~~~ini
ExecStart=/usr/bin/java -jar /opt/javaapp/app.jar
~~~

không đòi hỏi `JAVA_HOME` nếu `/usr/bin/java` trỏ đúng phiên bản. Khi một công cụ cần biến này, hãy xác định đường dẫn JDK **tại hệ điều hành/kiến trúc đang dùng**. Trên Linux có thể tham khảo:

~~~bash
readlink -f /usr/bin/javac

# Với JDK chuẩn có cấu trúc <JDK_HOME>/bin/javac:
dirname "$(dirname "$(readlink -f /usr/bin/javac)")"
~~~

Lệnh thứ hai minh họa cách lấy thư mục cha của `bin`. Cần kiểm tra đường dẫn thực tế, không viết cứng `/usr/lib/jvm/java-17-openjdk-amd64` trên mọi host vì tên thư mục có thể thay đổi theo distro và kiến trúc CPU.

Nếu ứng dụng cần `JAVA_HOME`, đặt nó trong cấu hình của **dịch vụ ứng dụng** hoặc môi trường thực thi tương ứng. Tránh sửa `/etc/environment` hoặc profile toàn máy chỉ để hỗ trợ một tiến trình, nhất là khi host có nhiều ứng dụng sử dụng các JDK khác nhau.

## 7. Xác minh quyền và chốt hợp đồng cho bước triển khai JAR

Sau playbook, dự kiến:

~~~text
/opt/javaapp/        root:javaapp    0750
/etc/javaapp/        root:javaapp    0750
/var/lib/javaapp/    javaapp:javaapp 0750
~~~

Dùng các lệnh kiểm tra sau trên host thử nghiệm:

~~~bash
id javaapp
getent passwd javaapp
getent group javaapp

ls -ld /opt/javaapp /etc/javaapp /var/lib/javaapp

# Thử quyền theo chính danh tính runtime
sudo -u javaapp test -r /opt/javaapp
sudo -u javaapp test -w /var/lib/javaapp

# Thao tác sau được kỳ vọng thất bại: runtime không được ghi thư mục artifact
sudo -u javaapp test -w /opt/javaapp
~~~

Lệnh cuối trả mã khác 0 là **kết quả mong đợi** trong mô hình owner/mode đã chọn, trừ khi có ACL bổ sung hoặc quyền khác được cấp cho tài khoản. Không dùng nó như một task mặc định “phải thành công” trong playbook.

Khi triển khai JAR ở bước tiếp theo, có thể sử dụng module `copy` hoặc `get_url` với nguồn artifact đã được xác minh, chẳng hạn:

~~~yaml
# Đoạn minh họa bước tiếp theo, không nằm trong playbook chuẩn bị JDK
- name: Đặt artifact ứng dụng để javaapp chỉ có quyền đọc
  ansible.builtin.copy:
    src: files/app.jar
    dest: /opt/javaapp/app.jar
    owner: root
    group: javaapp
    mode: "0640"
  notify: Restart Java app
~~~

Nguồn `files/app.jar` trong ví dụ phải được đặt ở đường dẫn controller mà loader của Ansible tìm đúng, như thư mục `files/` tương ứng với playbook/role. Artifact cần đến từ pipeline build có quản lý phiên bản, checksum và nguồn phát hành tin cậy. Đoạn task chỉ minh họa quyền file, chưa cung cấp handler `Restart Java app` hoặc triển khai thực tế.

Tài khoản `javaapp` không được quyền thay `app.jar`, nhưng có thể đọc file qua nhóm `javaapp`. Khi dùng một service unit systemd, có thể chỉ rõ:

~~~ini
# /etc/systemd/system/javaapp.service
# Ví dụ cho giai đoạn triển khai ứng dụng, chưa tạo/chạy ở bước này
[Unit]
Description=Demo Java application
After=network.target

[Service]
Type=simple
User=javaapp
Group=javaapp
WorkingDirectory=/var/lib/javaapp
ExecStart=/usr/bin/java -jar /opt/javaapp/app.jar
Restart=on-failure

[Install]
WantedBy=multi-user.target
~~~

Unit trên chỉ có ý nghĩa sau khi file JAR tồn tại và đã có cấu hình ứng dụng cần thiết. Không khởi động unit chỉ vì bước cài JDK hoàn tất. Khi áp dụng thật, cần bổ sung giới hạn tài nguyên, cách cấp bí mật, log, điều kiện readiness, chính sách restart và hardening theo yêu cầu vận hành.

### Tại sao không đặt ownership của `/opt/javaapp` thành `javaapp:javaapp`?

Nếu tiến trình Java có thể sửa trực tiếp tệp thực thi của chính nó, lỗi trong ứng dụng có thể dẫn đến thay đổi artifact ngoài kiểm soát của pipeline. Để root/pipeline giữ quyền ghi artifact, còn user runtime chỉ được đọc, giúp duy trì ranh giới trách nhiệm. Ngược lại, dữ liệu state cần ghi thường xuyên nên phải thuộc về user runtime.

## 8. Vận hành trên nhiều máy với inventory, giới hạn và check mode

### 8.1. Trình tự kiểm tra thực tế

Tại thư mục `java-infra/`, với Ansible controller có kết nối và quyền phù hợp:

~~~bash
# 1. Xem host thực sự thuộc nhóm nào
ansible-inventory -i inventory/hosts.yml --graph

# 2. Xem phạm vi máy mà playbook sẽ chọn
ansible-playbook -i inventory/hosts.yml \
  playbooks/prepare-java.yml --list-hosts

# 3. Kiểm tra cấu trúc và cú pháp
ansible-playbook -i inventory/hosts.yml \
  playbooks/prepare-java.yml --syntax-check

# 4. Mô phỏng trên một máy canary
ansible-playbook -i inventory/hosts.yml \
  playbooks/prepare-java.yml \
  --check --diff --limit java-canary.example.net

# 5. Chạy thật trên canary sau khi review
ansible-playbook -i inventory/hosts.yml \
  playbooks/prepare-java.yml \
  --limit java-canary.example.net

# 6. Chạy lại trên canary để kiểm tra idempotence
ansible-playbook -i inventory/hosts.yml \
  playbooks/prepare-java.yml \
  --limit java-canary.example.net
~~~

`--syntax-check` không chứng minh SSH, sudo hoặc repository đã hoạt động. `--check` cũng không cài package hay tạo user thật, nên playbook mẫu **bỏ qua những kiểm tra lệnh cần runtime đã chuẩn bị** trong chế độ này. Khi muốn xác nhận `java`/`javac` và quyền ghi, vẫn cần một lần chạy thật trên máy thử hoặc môi trường dùng riêng cho bài học.

Nếu cùng nhóm host chạy playbook song song với thay đổi package từ công cụ khác, có thể gặp lock của package manager hoặc trạng thái đua. Nên điều phối rollout và pipeline để các công cụ không cập nhật cùng một nền tảng ngoài dự kiến.

### 8.2. Mở rộng triển khai sau canary

Khi đã kiểm chứng trên host đầu tiên, có thể mở rộng theo nhóm có kiểm soát. Ansible hỗ trợ keyword `serial` ở cấp play, ví dụ:

~~~yaml
- name: Chuẩn bị từng máy một
  hosts: java_nodes
  serial: 1
  become: true
  gather_facts: true
  tasks:
    # Các task chuẩn bị JDK và service account được tái sử dụng tại đây.
~~~

Đây là **minh họa cách giới hạn số host chạy đồng thời**, không phải bản thay thế đầy đủ của playbook mục 5. Trong dự án có nhiều nhiệm vụ, nên trích logic thành một role để tránh copy task và giữ cùng hợp đồng biến giữa staging/production.

### 8.3. Đọc kết quả `changed` và `ok`

Một lần chạy đầu có thể báo `changed` với việc cài package, tạo group/user hoặc tạo directory. Lần chạy tiếp theo với điều kiện không đổi thường báo `ok` cho các task ấy. Nếu lần chạy sau liên tục báo `changed`, hãy kiểm tra:

- Có automation khác đang sửa ownership/mode hoặc thông tin account?
- Biến từ `group_vars` hoặc `host_vars` có bị ghi đè theo thứ tự ưu tiên của Ansible?
- Hệ điều hành/package manager có cập nhật package hoặc thay metadata không?
- Có task dùng `command`/`shell` không gắn điều kiện trạng thái, khiến mỗi lần chạy đều báo changed?

Không đánh giá idempotence chỉ bằng số `changed=0`: cần đảm bảo **trạng thái thật đúng yêu cầu**, đặc biệt với Java version và quyền runtime.

## 9. Mở rộng thành role để tái sử dụng

Khi cùng quy trình chuẩn bị JDK và tài khoản Java được dùng cho nhiều ứng dụng, có thể đóng gói thành role `java_runtime` với cấu trúc:

~~~text
roles/
└── java_runtime/
    ├── defaults/
    │   └── main.yml
    ├── meta/
    │   └── argument_specs.yml
    ├── tasks/
    │   └── main.yml
    └── README.md
~~~

Role có thể công bố các biến như `java_runtime_jdk_major`, `java_runtime_user`, `java_runtime_install_dir` và hệ điều hành được hỗ trợ. **Không mở tùy ý mọi đường dẫn và tùy chọn module** nếu không có nhu cầu thực tế. Một contract rõ ràng nên quy định:

| Nhóm đầu vào | Nên là public? | Gợi ý |
|---|---|---|
| Phiên bản JDK được hỗ trợ | Có | Giới hạn tập phiên bản đã thử nghiệm và ánh xạ package |
| User/group dịch vụ | Có | Giá trị mặc định ổn định, có kiểm tra tên và xung đột |
| Thư mục cài, cấu hình, state | Có nếu các dự án cần khác nhau | Kiểm tra path tuyệt đối, owner/mode nhất quán |
| Tên package nội bộ theo distro | Thường là internal | Xác định từ mapping đã được kiểm thử |
| Danh sách task, tên handler | Internal | Không bắt người gọi biết cách cài đặt bên trong |
| Hostname, cổng SSH, mật khẩu sudo | Bên ngoài role | Do inventory, connection và secret management điều phối |

Role nên mô tả kiểu dữ liệu và ràng buộc qua `meta/argument_specs.yml`, kiểm tra các điều kiện nghiệp vụ bằng `assert` trước khi thay đổi host. Với các môi trường có nhiều team, có thể phát hành role trong Ansible collection và gọi bằng FQCN, chẳng hạn `acme.platform.java_runtime` (nếu collection thực sự được tạo/cài đặt tương ứng).

### Liên hệ với Ansible Vault

**Tài khoản dịch vụ Linux không mặc nhiên cần mật khẩu đăng nhập.** Không tự tạo `javaapp_password` hoặc lưu mật khẩu ngẫu nhiên trong inventory chỉ vì role tạo user. Với tài khoản chỉ chạy service systemd, `password_lock: true` cùng chính sách OS phù hợp thường đơn giản và ít rủi ro hơn việc phát tán một password không cần thiết.

Nếu ứng dụng sau đó cần kết nối database hay gọi API, hãy quản lý credential ứng dụng bằng Vault hoặc nguồn bí mật tổ chức cho phép. Phân biệt:

- Bí mật cần cung cấp cho **ứng dụng Java** (DB password, token).
- Mật khẩu dùng để **mở tệp Ansible Vault** trên controller.
- Thông tin xác thực **SSH/sudo** để Ansible quản lý host.

Ba loại này có vòng đời, người sở hữu và quyền truy cập riêng. Tránh để giá trị thật trong `group_vars` bản rõ, debug output, environment công khai hoặc command line; áp dụng `no_log` khi task xử lý dữ liệu nhạy cảm, đồng thời kiểm soát log và artifact của pipeline.

## 10. Những lỗi phổ biến và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| `No package matching ...` | Repo chưa bật, distro không có package đã khai báo | Kiểm tra distro/version, repository và tên gói trước khi thay mapping |
| `Failed to lock apt/dnf database` | Một quá trình cập nhật package đang chạy | Kiểm tra tác vụ song song, điều phối lịch cập nhật; không xóa lock tùy tiện |
| `/usr/bin/java` chạy Java 21 sau khi cài JDK 17 | Alternatives đang chọn bản khác | Xem `readlink -f` và chính sách nhiều JDK; cấu hình rõ cho dịch vụ cần 17 |
| `javac: command not found` | Chỉ có JRE hoặc gói compiler chưa cài | Kiểm tra gói JDK (không phải runtime-only), PATH và symlink |
| `nologin shell` không tồn tại | Sai đường dẫn giữa distro hoặc biến thể OS | Dùng `stat` và mapping đúng cho nền tảng |
| `useradd: user already exists` khi dùng shell thô | Script không idempotent | Dùng `ansible.builtin.user` và kiểm tra account hiện có |
| Tạo user thất bại vì group không tồn tại | Thứ tự task sai | Tạo `group` trước `user` |
| `Permission denied` khi ứng dụng ghi state | Owner/group/mode của `/var/lib/javaapp` sai | Đối chiếu quyền directory và các thư mục cha; chạy test với `become_user` |
| `Permission denied` khi đọc JAR | Group của artifact khác group runtime, mode quá chặt | Cấp `root:javaapp` và quyền đọc/traverse phù hợp |
| User runtime có thể sửa `app.jar` | Artifact được gán owner `javaapp` hoặc mode cho phép group ghi | Giữ artifact thuộc root/pipeline, chỉ cấp runtime quyền đọc |
| `become: true` lỗi | Tài khoản SSH không được sudo hoặc thiếu phương thức cấp quyền | Điều chỉnh quyền và cấu hình privilege escalation đúng quy trình |
| Check mode báo nhiều task bị skip | Task `command` không mô phỏng được hoặc hậu điều kiện chưa tồn tại | Kiểm tra trên máy thử thật; không coi check mode là bằng chứng vận hành |
| Thêm máy mới làm playbook fail | Distro/version mới chưa có mapping | Bổ sung hỗ trợ có kiểm thử, không cho qua assert vô điều kiện |
| Hai playbook liên tục sửa owner/mode qua lại | Nhiều nguồn cùng quản lý thư mục | Thống nhất trách nhiệm quản lý và contract quyền của từng path |

### Một số phản ví dụ đáng tránh

**Cài JDK bằng script tải tùy ý:**

~~~yaml
# Không nên dùng thay cho package manager khi chưa có kiểm soát nguồn
- name: Cài Java bằng shell script không kiểm soát
  ansible.builtin.shell: "curl https://example.invalid/install-jdk.sh | sh"
~~~

Cách này khó kiểm soát tính toàn vẹn, trạng thái `changed`, phiên bản và quyền của nội dung được thực thi. Nếu phải cài bản phân phối JDK từ artifact bên ngoài repository, cần quản lý chữ ký/checksum, nguồn nội bộ và version rõ ràng.

**Chạy ứng dụng bằng root:**

~~~ini
# Cách làm cần tránh cho một ứng dụng thông thường
[Service]
User=root
ExecStart=/usr/bin/java -jar /opt/javaapp/app.jar
~~~

Ứng dụng không cần quyền root để xử lý yêu cầu web thông thường. Hãy tách user runtime và chỉ cấp capability/quyền đặc biệt khi có lý do kỹ thuật được review.

**Mở toàn bộ thư mục ở mode 0777:**

~~~yaml
# Tránh trong môi trường dùng chung
mode: "0777"
~~~

`0777` khiến bất kỳ user cục bộ nào cũng có thể ghi, làm mất ranh giới quyền. Giải pháp đúng là xác định owner, group, mode và ACL cụ thể.

## 11. Bài tập thực hành

**Bối cảnh:** Doanh nghiệp có ba máy Linux trong nhóm `java_nodes`: một canary Ubuntu 22.04, một máy production Ubuntu 24.04 và một máy RHEL 9. Ứng dụng sẽ chạy với tên `payment-api`, lưu artifact dưới `/opt/payment-api` và ghi dữ liệu vào `/var/lib/payment-api`. Bản build đã được xác minh là tương thích OpenJDK 17.

### Yêu cầu thực hiện

1. Tạo inventory và nhóm biến riêng, dùng tài khoản runtime `payment-api` thay cho `javaapp`, giữ các đường dẫn đã nêu.
2. Điều chỉnh mapping package theo distro đúng như phạm vi bài tập. Giải thích tại sao không hardcode `openjdk-17-jdk` cho RHEL.
3. Tạo group, system user không dùng login shell và thư mục install/config/state với ownership và mode tương ứng. Không đặt mật khẩu Linux không cần thiết cho account.
4. Bổ sung kiểm tra `java -version`, `javac -version` và dùng `readlink -f` nếu phiên bản đang hoạt động không phải 17.
5. Chạy `--syntax-check`, `--check --diff --limit` trên canary, sau đó chạy thật trên canary khi môi trường cho phép.
6. Chạy lại playbook và giải thích mọi task còn báo `changed`. Thử thay đổi sai quyền của thư mục state trong môi trường lab rồi chạy lại, quan sát Ansible sửa đúng về `0750`.
7. Mô tả quyền cần thiết của một JAR do root sở hữu để account `payment-api` đọc được mà không thể ghi đè.
8. Giả sử ứng dụng cần token dịch vụ, đề xuất nguồn bí mật phù hợp và phân biệt token đó với mật khẩu Ansible Vault và SSH.
9. Lên kế hoạch triển khai hai host production theo đợt, dùng `--limit` hoặc `serial` và xác nhận ứng dụng ở mỗi đợt trước khi mở rộng.

### Câu hỏi kiểm tra hiểu bài

- Vì sao `system: true` không thay thế việc kiểm tra user đã tồn tại?
- `state: present` có bảo đảm Java đúng chính xác bản patch không?
- Khi có Java 11, 17 và 21 cùng cài, làm sao biết Java nào sẽ chạy bằng `/usr/bin/java`?
- Tại sao root nên sở hữu JAR, nhưng tài khoản dịch vụ nên sở hữu thư mục dữ liệu?
- Vì sao không thể dùng một lượt `--check` để khẳng định package mới đã được cài và `java -version` đã đúng?
- Nếu ứng dụng không cần `javac`, việc chọn chỉ cài runtime thay vì JDK phải được điều chỉnh ở những điểm nào của contract/kiểm chứng?

**Tiêu chí hoàn thành:** Bạn cài đúng gói JDK trên từng distro đã hỗ trợ, xác nhận phiên bản được chọn, tạo account dịch vụ không đặc quyền, thiết lập quyền file và directory, chạy lại playbook nhất quán, và biết cách bàn giao môi trường cho bước triển khai JAR/systemd.

## 12. Tổng kết kiến thức

Chuẩn bị máy chủ cho Java bằng Ansible là một chuỗi điều kiện cần kiểm soát: **chọn phiên bản JDK → xác định package theo distro → cài đặt khai báo → tạo group/user dịch vụ → gán quyền thư mục → xác minh Java và runtime account → triển khai có kiểm soát trên nhiều host**.

Các module `ansible.builtin.package`, `group`, `user`, `file`, `assert` và `command` thể hiện trạng thái mong muốn và điều kiện kiểm chứng rõ ràng. Tách tài khoản automation khỏi tài khoản `javaapp`, giữ artifact/config thuộc root và dữ liệu runtime thuộc service user giúp giảm đặc quyền không cần thiết. Khi kết hợp inventory, biến Jinja2, roles, collections, Vault và `--check --diff` đúng phạm vi, nhóm DevOps có thể chuẩn bị nhiều máy Java nhất quán trước khi đưa ứng dụng vào hoạt động.

