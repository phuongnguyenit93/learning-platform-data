# Quản lý kho gói, khóa ký và phiên bản phần mềm bằng Ansible

## 1. Ba lớp của quản lý phần mềm

Trong vận hành Linux, cài một gói phần mềm chỉ là một bước. Để máy chủ nhận đúng bản phát hành và có thể tái tạo cấu hình, người vận hành còn phải quản lý **repository**, **khóa dùng để xác minh chữ ký**, **phiên bản được phép cài** và **chính sách cập nhật**.

- **Repository** xác định gói đến từ đâu, metadata được tải từ nguồn nào và gói nào có thể được chọn.
- **Khóa ký** giúp xác minh metadata hoặc package có được ký bởi danh tính phát hành đáng tin cậy hay không.
- **Phiên bản và chính sách cập nhật** quyết định máy cài bản nào, có được nâng cấp hay cần giữ cố định trong một giai đoạn triển khai.

Ansible cung cấp module theo từng họ hệ điều hành. Debian/Ubuntu thường dùng ansible.builtin.apt_repository, ansible.builtin.apt và ansible.builtin.dpkg_selections. RHEL và các hệ RPM thường dùng ansible.builtin.yum_repository, ansible.builtin.dnf và ansible.builtin.rpm_key.

~~~mermaid
flowchart TD
    P["Chính sách phần mềm<br/>nguồn, khóa, phiên bản"]
    K["Cài khóa đã xác minh<br/>keyring / RPM key"]
    R["Khai báo repository<br/>URL, suite, gpgcheck"]
    M["Làm mới metadata"]
    G["Cài hoặc cập nhật gói"]
    V["Xác minh phiên bản và nguồn"]
    P --> K --> R --> M --> G --> V
~~~

Không cài gói từ nguồn mới trước khi xác minh khóa và cấu hình tin cậy. HTTPS bảo vệ kênh truyền; chữ ký package/repository xác minh nội dung theo khóa công khai đã tin cậy. Hai cơ chế bổ sung cho nhau.

## 2. Những khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Repository | Nguồn lưu metadata và gói | Ubuntu archive, mirror nội bộ |
| Suite / distribution | Nhánh phát hành Debian repository | noble, bookworm |
| Component | Phân vùng gói | main, universe |
| Repository ID | Tên nguồn RPM | vendor-stable |
| Signing key | Khóa công khai xác minh chữ ký | OpenPGP key của nhà cung cấp |
| Keyring | Tập khóa công khai được package manager tin cậy | /etc/apt/keyrings/vendor.gpg |
| Package metadata | Version, phụ thuộc, checksum và nguồn | APT index, DNF repodata |
| Package version | Phiên bản theo quy tắc của distro | Version Debian hoặc NEVRA của RPM |
| Pin / hold | Hạn chế lựa chọn hoặc nâng cấp phiên bản | APT preferences, dpkg hold |

Với APT, khóa archive được dùng để xác minh chữ ký metadata (InRelease hoặc Release.gpg); metadata liên hệ tới index và gói bằng checksum. Với RPM/DNF, gpgcheck xác minh chữ ký gói; repo_gpgcheck xác minh metadata khi nguồn có cung cấp chữ ký tương ứng.

Không nên tắt xác minh chữ ký chỉ vì TLS đã hoạt động. Cũng không bật repo_gpgcheck cho nguồn không ký repodata rồi bỏ qua lỗi. Cấu hình phải theo mô hình ký của nhà cung cấp.

## 3. Quy trình trước khi thêm repository

Trước khi thêm nguồn phần mềm vào nhiều máy, xác định:

1. **Hệ điều hành:** distro, release, architecture và phiên bản package manager.
2. **URL chính thức:** repository hỗ trợ đúng distro, suite và architecture không?
3. **Danh tính khóa:** fingerprint lấy từ kênh tin cậy nào? Khóa có đúng nhà phát hành và còn hiệu lực không?
4. **Phạm vi tin cậy:** khóa chỉ xác minh repository tương ứng hay được tin cậy toàn hệ thống?
5. **Phiên bản:** cần bản cố định, dải version hay bản mới nhất được phép?
6. **Cập nhật:** thời gian bảo trì, phê duyệt, reboot và rollback được quản lý thế nào?
7. **Kiểm chứng:** làm sao chứng minh gói đến từ nguồn và có phiên bản mong muốn?

Tên tệp khóa hoặc hostname repository không chứng minh nguồn đáng tin. Với production, dùng URL chính thức hoặc mirror được phê duyệt, xác minh fingerprint độc lập và ghi nhận quy trình luân chuyển khóa.

## 4. Debian/Ubuntu: keyring riêng và signed-by

### 4.1. Thu hẹp phạm vi tin cậy

Với APT hiện đại, nên lưu khóa theo repository trong thư mục như /etc/apt/keyrings và tham chiếu bằng signed-by trong cấu hình nguồn. Cách này giới hạn khóa của nhà cung cấp vào repository tương ứng, thay vì thêm khóa vào kho tin cậy toàn cục.

Không nên dùng apt-key add trong hướng dẫn mới. apt-key đã deprecated; mô hình khóa toàn cục khiến phạm vi tin cậy khó kiểm soát. Trên hệ cũ chưa hỗ trợ keyring riêng, theo tài liệu của phiên bản APT đang chạy và có kế hoạch nâng cấp.

### 4.2. Tạo keyring và repository

Giả sử nhà cung cấp phát hành tệp GPG keyring ở URL chính thức. URL và checksum dưới đây là placeholder; phải thay bằng giá trị đã xác minh độc lập.

~~~yaml
---
- name: Cấu hình repository vendor trên Debian hoặc Ubuntu
  hosts: web
  become: true
  gather_facts: true
  vars:
    vendor_keyring_url: "https://packages.example.invalid/keys/vendor-archive-keyring.gpg"
    vendor_keyring_checksum: "sha256:REPLACE_WITH_PUBLISHED_SHA256"
    vendor_keyring_path: /etc/apt/keyrings/vendor-archive-keyring.gpg
    vendor_repository: >-
      deb [arch=amd64 signed-by=/etc/apt/keyrings/vendor-archive-keyring.gpg]
      https://packages.example.invalid/apt stable main
  tasks:
    - name: Tạo thư mục keyrings
      ansible.builtin.file:
        path: /etc/apt/keyrings
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Tải keyring và xác minh checksum
      ansible.builtin.get_url:
        url: "{{ vendor_keyring_url }}"
        dest: "{{ vendor_keyring_path }}"
        checksum: "{{ vendor_keyring_checksum }}"
        owner: root
        group: root
        mode: '0644'

    - name: Khai báo repository với keyring riêng
      ansible.builtin.apt_repository:
        repo: "{{ vendor_repository }}"
        filename: vendor
        state: present
        update_cache: true
~~~

file tạo thư mục; get_url tải keyring đến managed host và xác minh checksum; signed-by giới hạn khóa cho repository đã khai báo; apt_repository quản lý nguồn và làm mới metadata. Không giữ placeholder checksum khi triển khai thật.

URL, suite stable, component main và kiến trúc amd64 chỉ minh họa. Repository thật có thể yêu cầu codename của distro hoặc architecture khác. Dùng đúng tài liệu nhà cung cấp.

### 4.3. Chọn suite theo facts

~~~yaml
- name: Hiển thị distro và codename
  ansible.builtin.debug:
    msg:
      distribution: "{{ ansible_facts['distribution'] }}"
      version: "{{ ansible_facts['distribution_version'] }}"
      codename: "{{ ansible_facts['distribution_release'] | default('unknown') }}"
~~~

Facts phải được thu thập trước. Không áp suite Ubuntu cho Debian hoặc ngược lại. Nếu nhà cung cấp chỉ hỗ trợ một số release, hãy dùng assert để dừng playbook khi host nằm ngoài phạm vi.

## 5. Debian/Ubuntu: cài và khóa phiên bản

### 5.1. Cài phiên bản cụ thể

~~~yaml
- name: Cài phiên bản Nginx đã được kiểm thử
  ansible.builtin.apt:
    name: "nginx=1.24.0-1ubuntu2"
    state: present
    update_cache: true
    cache_valid_time: 3600
  become: true
~~~

Version trên chỉ minh họa định dạng. Phiên bản khả dụng thay đổi theo release, repository, architecture và thời điểm. Kiểm tra ứng viên trên đúng máy:

~~~bash
apt-cache policy nginx
apt-cache madison nginx
~~~

APT có thể không còn phục vụ bản cũ nếu mirror đã dọn gói. Khi version không tồn tại, task có thể thất bại; không tự chuyển sang bản mới hơn nếu chưa có quyết định chính sách.

### 5.2. present, latest và absent

| Cách khai báo | Ý nghĩa | Khi cân nhắc |
|---|---|---|
| state: present với tên gói | Bảo đảm có gói, chọn ứng viên theo APT policy | Chấp nhận ứng viên hiện tại |
| state: latest | Nâng lên bản mới nhất khả dụng | Có cửa sổ cập nhật và kiểm thử |
| name: package=version, present | Yêu cầu phiên bản cụ thể | Tái tạo bản phát hành đã kiểm thử |
| state: absent | Gỡ gói | Có phê duyệt gỡ bỏ |

latest không có nghĩa phiên bản mới nhất trên Internet; đó là bản APT nhìn thấy và chọn theo repository, pin priority và policy. Với production cần tái lập, không nên dùng latest vô điều kiện.

### 5.3. Giữ gói bằng dpkg hold

~~~yaml
- name: Giữ phiên bản nginx hiện tại
  ansible.builtin.dpkg_selections:
    name: nginx
    selection: hold
  become: true
~~~

Khi cho phép cập nhật lại:

~~~yaml
- name: Bỏ hold nginx
  ansible.builtin.dpkg_selections:
    name: nginx
    selection: install
  become: true
~~~

Hold ngăn nâng cấp theo cơ chế dpkg, nhưng không thay thế APT preferences hoặc quyết định version trong playbook. Ghi nhận lý do hold, người chịu trách nhiệm và thời điểm rà soát; hold vô thời hạn có thể khiến máy bỏ lỡ bản vá bảo mật.

### 5.4. Pin bằng APT preferences

~~~yaml
- name: Tạo chính sách ưu tiên nguồn vendor
  ansible.builtin.copy:
    dest: /etc/apt/preferences.d/vendor-example
    owner: root
    group: root
    mode: '0644'
    content: |
      Package: example-agent
      Pin: origin "packages.example.invalid"
      Pin-Priority: 700
  become: true
~~~

Origin và priority phải phù hợp metadata thật. Giá trị pin có thể khiến một nguồn thắng nguồn khác hoặc ảnh hưởng lựa chọn downgrade. Luôn kiểm tra apt-cache policy trước khi áp dụng rộng.

## 6. RHEL/Fedora và hệ RPM: khóa GPG và DNF

### 6.1. Nhập khóa RPM với fingerprint

~~~yaml
- name: Tin cậy khóa ký của repository vendor
  ansible.builtin.rpm_key:
    key: "https://packages.example.invalid/keys/RPM-GPG-KEY-vendor"
    state: present
    fingerprint:
      - "REPLACE_WITH_VERIFIED_FINGERPRINT"
  become: true
~~~

Fingerprint phải được lấy và xác minh từ kênh tin cậy của nhà cung cấp. Thay placeholder bằng fingerprint chính xác; không bỏ xác minh danh tính khóa để playbook chạy qua.

### 6.2. Khai báo repository

~~~yaml
- name: Khai báo repository RPM của vendor
  ansible.builtin.yum_repository:
    name: vendor-stable
    description: Vendor stable packages
    baseurl: "https://packages.example.invalid/rpm/stable/$releasever/$basearch/"
    enabled: true
    gpgcheck: true
    gpgkey: "https://packages.example.invalid/keys/RPM-GPG-KEY-vendor"
    repo_gpgcheck: false
  become: true
~~~

gpgcheck: true yêu cầu xác minh chữ ký gói RPM bằng khóa tin cậy. gpgkey chỉ tới khóa xác minh. repo_gpgcheck liên quan chữ ký metadata repository; ví dụ đặt false vì không giả định mọi nhà cung cấp ký repodata. Nếu nguồn hỗ trợ ký metadata, hãy cấu hình và bật theo tài liệu của họ.

$releasever và $basearch là macro của repository RPM, không phải biến Jinja2. Không đổi thành {{ releasever }} khi chưa định nghĩa biến Ansible tương ứng.

yum_repository là module ansible-core quản lý tệp repo kiểu yum/dnf. Kiểm tra tham số theo phiên bản đang dùng:

~~~bash
ansible-doc ansible.builtin.yum_repository
ansible-doc ansible.builtin.rpm_key
~~~

### 6.3. Cài phiên bản RPM

~~~yaml
- name: Cài phiên bản example-agent cụ thể
  ansible.builtin.dnf:
    name: "example-agent-2.4.1-3.el9"
    state: present
    update_cache: true
  become: true
~~~

RPM phân biệt name, epoch, version, release và architecture (NEVRA); chỉ ghi version upstream đôi khi chưa xác định được gói duy nhất. Xem phiên bản và nguồn:

~~~bash
dnf info example-agent
dnf list --showduplicates example-agent
dnf repoquery --info example-agent
~~~

Nếu cần rollback/downgrade, kiểm tra gói cũ còn trong repository/cache và tương thích phụ thuộc. Không giả định state: present luôn tự động downgrade; dùng tham số và quy trình phù hợp module/package manager.

## 7. Cập nhật metadata và kiểm soát nâng cấp

APT:

~~~yaml
- name: Làm mới APT cache
  ansible.builtin.apt:
    update_cache: true
    cache_valid_time: 3600
  become: true
~~~

DNF:

~~~yaml
- name: Làm mới DNF metadata
  ansible.builtin.dnf:
    update_cache: true
  become: true
~~~

Làm mới cache có thể truy cập mạng và mất thời gian. Trong môi trường mirror nội bộ, proxy hoặc air-gapped, cần cấu hình riêng.

Cập nhật toàn hệ thống có tác động rộng:

~~~yaml
- name: Cập nhật mọi gói trên Debian hoặc Ubuntu
  ansible.builtin.apt:
    upgrade: dist
    update_cache: true
  become: true
~~~

~~~yaml
- name: Cập nhật mọi gói trên hệ DNF
  ansible.builtin.dnf:
    name: "*"
    state: latest
    update_cache: true
  become: true
~~~

Hai task có thể cập nhật thư viện, kernel, service hoặc gói nền tảng ảnh hưởng ứng dụng. Không đặt vào playbook cấu hình chạy thường xuyên mà không có cửa sổ bảo trì, kiểm thử và chính sách reboot. Không phải mọi cập nhật đều yêu cầu reboot. Với cluster, cập nhật theo batch, dùng serial và health check để tránh cùng lúc làm mất toàn bộ năng lực phục vụ.

## 8. Xác minh package sau cài đặt

~~~yaml
- name: Thu thập thông tin gói đã cài
  ansible.builtin.package_facts:
    manager: auto

- name: Hiển thị bản ghi Nginx
  ansible.builtin.debug:
    msg: "{{ ansible_facts['packages']['nginx'] | default([]) }}"
~~~

Cấu trúc ansible_facts['packages'] phụ thuộc package manager và tên package; có thể có nhiều bản ghi. Kiểm tra dữ liệu thực tế trước khi viết assertion về version/release.

~~~yaml
- name: Đảm bảo Nginx có trong danh sách package
  ansible.builtin.assert:
    that:
      - "'nginx' in ansible_facts['packages']"
    fail_msg: "Nginx chưa được cài trên host {{ inventory_hostname }}"
~~~

Để kiểm tra version chính xác, xác nhận schema package facts trên distro mục tiêu. Không dùng so sánh chuỗi đơn giản cho mọi hệ nếu version có epoch, release hoặc hậu tố vendor.

Task kiểm tra trực tiếp trên Debian/Ubuntu:

~~~yaml
- name: Đọc phiên bản nginx từ dpkg
  ansible.builtin.command: dpkg-query -W nginx
  register: nginx_version
  changed_when: false
  failed_when: nginx_version.rc != 0
~~~

Task này chỉ phù hợp Debian/Ubuntu và giả định gói đã cài. Trên RPM có thể dùng rpm -q hoặc công cụ truy vấn DNF. Để kiểm tra nguồn ứng viên, APT dùng apt-cache policy package-name; DNF dùng dnf info package-name hoặc repoquery.

## 9. Phân tách biến theo hệ điều hành

~~~yaml
---
- name: Cài agent theo họ hệ điều hành
  hosts: monitored
  become: true
  gather_facts: true
  tasks:
    - name: Cài agent trên Debian family
      ansible.builtin.apt:
        name: example-agent
        state: present
        update_cache: true
      when: ansible_facts['os_family'] == 'Debian'

    - name: Cài agent trên RedHat family
      ansible.builtin.dnf:
        name: example-agent
        state: present
        update_cache: true
      when: ansible_facts['os_family'] == 'RedHat'
~~~

Đây chỉ minh họa chọn module theo họ hệ điều hành. Repository, khóa và version thực tế cần cấu hình phù hợp distro/release. Host ngoài hai họ này sẽ bỏ qua cả hai task; nếu không hỗ trợ, dùng assert hoặc fail rõ ràng.

Group vars có thể giữ version khác nhau theo distro:

~~~yaml
# group_vars/debian.yml
example_agent_package: example-agent
example_agent_version: "2.4.1-1"
~~~

~~~yaml
# group_vars/redhat.yml
example_agent_package: example-agent
example_agent_version: "2.4.1-3.el9"
~~~

Không nhất thiết Debian và RPM dùng cùng chuỗi version dù cùng upstream release. Hãy khai báo đúng định dạng mà package manager của từng hệ hỗ trợ.

## 10. Kiểm tra trước khi rollout

~~~bash
ansible-inventory -i inventory.yml --graph
ansible-playbook -i inventory.yml site.yml --syntax-check
ansible-playbook -i inventory.yml site.yml --list-hosts

ansible-playbook -i inventory.yml site.yml \
  --limit web01 --check --diff

ansible-playbook -i inventory.yml site.yml --limit web01
~~~

--check và --diff có giới hạn theo module và package manager. Tải key, làm mới metadata, giao dịch cài đặt và tác dụng phụ từ package scripts không phải lúc nào cũng được mô phỏng đầy đủ. Check mode không thay thế thử nghiệm ở staging.

Trước khi rollout rộng, kiểm tra:

- Khóa có đúng fingerprint và chỉ tin cậy nguồn mong muốn không?
- Repository có đúng distro/release/architecture và mô hình ký không?
- Candidate version có đúng chính sách không?
- Có gói nào bị downgrade, remove hoặc nâng cấp kéo theo ngoài dự kiến không?
- Hold/pin có đang cản bản vá bảo mật cần thiết không?
- Có cần reboot/restart service không?
- Có đường quay lại bản trước và repository còn lưu bản đó không?

## 11. Luân chuyển khóa và thay đổi repository

Khóa ký có thể được thay mới khi hết hạn, bị thu hồi hoặc nhà cung cấp đổi quy trình. Quy trình điển hình:

1. Xác minh khóa mới và fingerprint qua kênh tin cậy độc lập.
2. Triển khai keyring mới theo kế hoạch chuyển tiếp.
3. Cập nhật repository để tham chiếu khóa mới hoặc tập khóa chuyển tiếp hợp lệ.
4. Làm mới metadata và xác minh chữ ký trên host đại diện.
5. Xác nhận giao dịch package hoạt động đúng với trust policy mới.
6. Gỡ khóa cũ khi không còn metadata/gói nào cần chữ ký cũ.

Không xóa khóa cũ nếu metadata hiện tại vẫn cần nó để xác minh. Khi chuyển repository, phân biệt thay mirror, đổi suite/component, đổi khóa ký và đổi chủ thể phát hành. Thay khóa hoặc chủ thể phát hành là thay đổi trust boundary cần được xem xét theo chính sách bảo mật.

## 12. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| APT NO_PUBKEY | Thiếu khóa hoặc signed-by sai đường dẫn | Xác minh fingerprint, keyring, owner/mode |
| APT EXPKEYSIG | Khóa hết hạn hoặc metadata ký bởi khóa không hợp lệ | Kiểm tra thông báo nhà cung cấp, luân chuyển khóa |
| Repository not signed | Nguồn không có metadata chữ ký đúng hoặc suite sai | Kiểm tra URL/suite; không tắt xác minh |
| DNF GPG check FAILED | Khóa sai/thiếu hoặc package không được ký bởi khóa tin cậy | Xác minh RPM key và repo |
| Không tìm thấy package | Sai release/architecture, cache cũ hoặc URL lỗi | Kiểm tra facts, URL và package policy |
| Version mong muốn không có | Repository không còn gói hoặc version string sai | Xác minh version/NEVRA và retention |
| APT giữ version cũ | Pin priority hoặc hold | Kiểm tra apt policy, holds và preferences |
| Package đổi ngoài dự kiến | Dùng latest, nhiều nguồn hoặc phụ thuộc kéo theo | Cố định candidate và thử staging |
| Khóa tin cậy toàn cục ngoài ý muốn | Dùng keyring toàn cục | Chuyển sang keyring riêng và signed-by |
| Không thấy repo mới | Chưa refresh metadata | Làm mới cache sau cấu hình |
| Metadata signature lỗi | Bật repo_gpgcheck với nguồn không ký metadata | Xác minh nhà cung cấp hỗ trợ metadata signing |
| Check mode không dự đoán hết | Module/transaction không hỗ trợ đầy đủ | Kiểm thử staging; không coi check mode là sandbox |

## 13. Ví dụ role cài agent theo distro

~~~yaml
# roles/example_agent/defaults/main.yml
example_agent_state: present
example_agent_update_cache: true
~~~

~~~yaml
# roles/example_agent/tasks/main.yml
- name: Cài agent trên Debian family
  ansible.builtin.apt:
    name: "{{ example_agent_package }}={{ example_agent_version }}"
    state: "{{ example_agent_state }}"
    update_cache: "{{ example_agent_update_cache }}"
  when: ansible_facts['os_family'] == 'Debian'

- name: Cài agent trên RedHat family
  ansible.builtin.dnf:
    name: "{{ example_agent_package }}-{{ example_agent_version }}"
    state: "{{ example_agent_state }}"
    update_cache: "{{ example_agent_update_cache }}"
  when: ansible_facts['os_family'] == 'RedHat'
~~~

Trước các task cài gói, role còn cần cấu hình keyring/repository riêng cho distro. Không thay bằng disable_gpg_check: true. Nếu package/version chưa được khai báo, dùng assertion:

~~~yaml
- name: Xác nhận version agent đã khai báo
  ansible.builtin.assert:
    that:
      - example_agent_package is defined
      - example_agent_version is defined
    fail_msg: "Cần khai báo package và version theo hệ điều hành"
~~~

Đây là khung minh họa; version, repository và tham số package phải được kiểm thử trên distro thật. Với RPM, production nên lưu chính xác NEVRA hoặc biểu thức version mà package manager hỗ trợ.

## 14. Bài thực hành củng cố

Thực hành trên VM dùng riêng hoặc staging được phép quản lý. Không dùng URL/fingerprint placeholder để triển khai:

1. Thu thập facts và xác nhận distro, release, architecture.
2. Kiểm tra repository và package candidate bằng APT hoặc DNF.
3. Dùng keyring riêng với signed-by cho repository APT thử nghiệm, hoặc nhập RPM key có fingerprint đã xác minh và bật gpgcheck.
4. Cài package ở version xác định rõ; ghi lại version và nguồn candidate.
5. Thử hold package APT, xác minh trạng thái rồi bỏ hold theo quy trình.
6. Thay version trên staging; dùng check/diff để đánh giá rồi chạy thật trên một host sau khi rà soát.
7. Mô phỏng checksum/fingerprint không khớp trong môi trường cô lập; xác nhận Ansible dừng thay vì tin khóa khác.
8. Lập kế hoạch thay khóa: cài khóa mới, xác minh repository, rồi gỡ khóa cũ theo giai đoạn.

Khi quản lý phần mềm bằng Ansible, hãy giữ rõ chuỗi tin cậy **repository → khóa đã xác minh → metadata/package được xác minh → phiên bản được chọn → trạng thái sau cài đặt**. Kết hợp module đúng hệ điều hành, chính sách pin/hold có thời hạn và kiểm chứng sau triển khai giúp máy chủ cài đúng phần mềm, cập nhật có kiểm soát và giảm rủi ro từ nguồn gói không đáng tin cậy.
