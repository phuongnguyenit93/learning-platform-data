# Thiết kế quay lui artifact và đánh giá tương thích dữ liệu

Triển khai ứng dụng bằng Ansible không dừng ở việc sao chép bản build mới rồi khởi động lại dịch vụ. Khi bản phát hành lỗi, đội vận hành cần biết **artifact nào từng chạy ổn định, cách kích hoạt lại artifact đó, dữ liệu hiện tại có còn tương thích với ứng dụng cũ hay không, và mức độ ảnh hưởng khi quay lui**.

Một thiết kế quay lui (*rollback*) đáng tin cậy phải xét đồng thời hai mặt:

1. **Quay lui artifact:** đổi phiên bản mã thực thi, cấu hình liên quan và tiến trình đang phục vụ về một phiên bản đã được kiểm thử.
2. **Tương thích dữ liệu:** bảo đảm phiên bản cũ vẫn hiểu và xử lý được schema cơ sở dữ liệu, dữ liệu đã được ghi, thông điệp, cache và định dạng API sau khi phiên bản mới đã chạy.

Trong chương **Triển khai ứng dụng** của lộ trình quản lý hạ tầng bằng Ansible, bài học này trình bày cách dùng inventory, biến, playbook, module và kiểm tra sức khỏe để vận hành nhiều host nhất quán; đồng thời giải thích vì sao **quay lại binary không đồng nghĩa khôi phục được trạng thái dữ liệu**.

## 1. Xác định chính xác đối tượng có thể quay lui

Một release ứng dụng thường gồm nhiều thành phần có vòng đời khác nhau:

| Thành phần | Ví dụ | Cách quay lui / lưu ý |
| --- | --- | --- |
| **Artifact** | `myapp-2026.12.01.1.tar.gz`, container image theo digest. | Giữ bản build bất biến; kích hoạt lại phiên bản trước. |
| **Cấu hình chạy** | Port, endpoint, feature flag, environment file. | Quản lý cùng thông tin tương thích của release; tránh ghi đè bí mật. |
| **Schema database** | Bảng, cột, chỉ mục, ràng buộc. | Phải có kế hoạch tương thích ngược hoặc quy trình phục hồi riêng. |
| **Dữ liệu nghiệp vụ** | Hàng dữ liệu mới, trạng thái giao dịch, bản ghi do ứng dụng mới tạo. | Không được tùy tiện xóa hoặc ghi đè để “quay lại”. |
| **Thông điệp và cache** | Payload trong queue, session, Redis key, cache serialization. | Version cũ phải đọc được dữ liệu còn tồn tại trong hệ thống. |
| **Phụ thuộc bên ngoài** | API, sự kiện, giao thức kết nối, dịch vụ đồng hành. | Thay đổi hợp đồng có thể khiến bản cũ chạy nhưng xử lý sai. |

**Artifact rollback** chỉ thay thứ đang chạy. Nếu ứng dụng mới đã xóa cột mà bản cũ bắt buộc phải đọc, việc phục hồi thư mục binary cũ vẫn dẫn đến lỗi. Tương tự, rollback ứng dụng không tự thu hồi email đã gửi, giao dịch đã ghi hoặc thông điệp đã phát.

### Hai câu hỏi bắt buộc trước khi cho phép rollback

- **Có thể kích hoạt lại phiên bản trước về mặt vận hành không?** Artifact còn nguyên, đường dẫn và checksum biết trước, dịch vụ hỗ trợ khởi động lại, host và tài nguyên vẫn phù hợp.
- **Phiên bản trước có hoạt động đúng với dữ liệu hiện hành không?** Schema, định dạng bản ghi, dữ liệu phát sinh và hợp đồng giữa các thành phần vẫn được hỗ trợ.

Chỉ khi cả hai nhóm điều kiện được thỏa mãn thì thao tác chuyển về artifact cũ mới là đường khôi phục an toàn.

## 2. Nguyên tắc thiết kế artifact có thể quay lui

### 2.1. Artifact phải bất biến và có định danh duy nhất

Một bản phát hành nên có:

- `release_id` do pipeline build tạo và không sử dụng lại cho nội dung khác.
- Địa chỉ tải hoặc digest xác định đúng bản build, tránh tag trôi như `latest`.
- SHA-256 hoặc chữ ký để phát hiện nội dung bị thay đổi; checksum phải đến từ **nguồn metadata đáng tin cậy** của pipeline.
- Thông tin commit, phiên bản runtime, dependency và yêu cầu schema tương ứng.
- Thời điểm/phạm vi triển khai và bản đã được xác nhận khỏe mạnh trước đó.

Ví dụ metadata lý tưởng:

```yaml
---
release_id: "2026.12.01.1"
artifact_url: "https://artifacts.example.invalid/myapp/2026.12.01.1/myapp.tar.gz"
artifact_sha256: "REPLACE_WITH_SHA256_FROM_TRUSTED_CI"
minimum_schema_version: 12
maximum_tested_schema_version: 14
build_commit: "REPLACE_WITH_COMMIT_ID"
```

Đây là **mẫu cấu hình**, không phải artifact tồn tại thật. Chuỗi checksum phải được thay bằng 64 ký tự hex thật từ CI trước khi chạy. Kho artifact ví dụ dùng tên miền `example.invalid` nhằm tránh vô tình triển khai nhầm.

Checksum giúp kiểm tra nội dung khớp với giá trị đã ghi nhận; **nó không tự chứng minh nguồn phát hành đáng tin** nếu kẻ tấn công có thể sửa cả artifact lẫn checksum. Với yêu cầu bảo mật cao, bổ sung xác thực kho, chữ ký phát hành và quyền phát hành theo CI/CD.

### 2.2. Không ghi đè bản đang chạy

Thay vì giải nén trực tiếp lên thư mục đang được dịch vụ sử dụng:

```text
/opt/myapp/
├── artifacts/
│   ├── myapp-2026.11.30.4.tar.gz
│   └── myapp-2026.12.01.1.tar.gz
├── releases/
│   ├── 2026.11.30.4/
│   │   └── bin/server
│   └── 2026.12.01.1/
│       └── bin/server
└── current -> /opt/myapp/releases/2026.12.01.1
```

Mỗi lần triển khai tải và kiểm tra bản mới vào một thư mục release **riêng**, rồi chuyển đường dẫn `current` sang bản đã sẵn sàng. Phiên bản trước được giữ lại trong thời gian rollback window.

Các thư mục `artifacts/` và `releases/` không nên chứa trạng thái thay đổi trong lúc ứng dụng chạy: upload của người dùng, session, log, dữ liệu nghiệp vụ hoặc các file bí mật cần nằm ở dịch vụ lưu trữ/thư mục quản lý riêng. Nếu ghi dữ liệu bền vững vào release directory, việc đổi symlink có thể khiến dữ liệu “biến mất” khỏi ứng dụng.

**Lưu ý về tính nguyên tử:** mẫu `ansible.builtin.file` với `state: link` giúp chuyển symlink theo trạng thái khai báo nhưng **không bảo đảm mọi hệ thống đều thực hiện chuyển hướng hoàn toàn atomic**. Nếu dịch vụ đòi chuyển hướng không có khoảng gián đoạn, hãy dùng cơ chế chuyển symlink atomic đã kiểm thử trên filesystem hoặc điều phối traffic qua load balancer và nhiều instance.

### 2.3. Quay lui là một quy trình đã được thử

Trước khi triển khai bản mới, biết rõ **đường quay lại bản khỏe mạnh gần nhất**, có thể thực thi trên từng host. Không đợi lỗi production mới tìm artifact trước đó, xác minh đường dẫn hay điều tra ai được cấp quyền khởi động dịch vụ.

## 3. Xây dựng ví dụ triển khai và quay lui bằng Ansible

Giả sử ứng dụng `myapp` chạy trên Linux dùng systemd, bản build là file `tar.gz` chứa `bin/server` có quyền thực thi. Tiến trình phục vụ HTTP trên `127.0.0.1:8080` và có endpoint `GET /health` trả mã `200` khi sẵn sàng. Máy điều khiển đã cài Ansible; các máy đích có SSH, Python và quyền `become`.

Bài thực hành **giả định đã tạo trước** tài khoản `myapp`, systemd unit `myapp.service`, các phụ thuộc runtime và cấu hình database bên ngoài release. Chẳng hạn unit được chuẩn bị riêng có thể chứa:

```ini
[Unit]
Description=Example MyApp service
After=network.target

[Service]
Type=simple
User=myapp
Group=myapp
WorkingDirectory=/opt/myapp/current
ExecStart=/opt/myapp/current/bin/server
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Đường dẫn và lệnh khởi động này chỉ hợp lệ nếu artifact thực sự có `bin/server` và chương trình hỗ trợ cấu hình cổng tương ứng. Triển khai trên host không có systemd unit hoặc dependency thì playbook mẫu sẽ lỗi; cần chuẩn bị điều kiện tiên quyết bằng role hệ thống phù hợp.

### 3.1. Inventory và release manifest

**`inventory.ini`**:

```ini
[app]
app01.example.internal ansible_user=deploy
app02.example.internal ansible_user=deploy
```

**`release.yml`** do pipeline cung cấp:

```yaml
---
release_id: "2026.12.01.1"
artifact_url: "https://artifacts.example.invalid/myapp/2026.12.01.1/myapp.tar.gz"
artifact_sha256: "REPLACE_WITH_SHA256_FROM_TRUSTED_CI"
```

Khi thực hành, thay hostname, URL và checksum bằng giá trị hợp lệ. Giữ thông tin này cùng bản ghi triển khai đã được phê duyệt. Nếu artifact chứa secret hoặc thiết lập môi trường, việc quay lui sẽ phức tạp vì bản phát hành có thể mang theo giá trị đã lỗi thời; nên **tách cấu hình và secret khỏi binary** theo ranh giới đã thiết kế.

### 3.2. Playbook triển khai theo từng host

**`deploy.yml`**:

```yaml
---
- name: Triển khai MyApp có khả năng quay lui artifact
  hosts: app
  become: true
  serial: 1

  vars:
    app_home: /opt/myapp
    release_path: "{{ app_home }}/releases/{{ release_id }}"
    artifact_path: "{{ app_home }}/artifacts/myapp-{{ release_id }}.tar.gz"
    current_path: "{{ app_home }}/current"

  pre_tasks:
    - name: Kiểm tra đầu vào của release
      ansible.builtin.assert:
        that:
          - release_id is defined
          - release_id is match('^[A-Za-z0-9][A-Za-z0-9._-]*$')
          - artifact_url is defined
          - artifact_url is match('^https://')
          - artifact_sha256 is defined
          - artifact_sha256 is match('^[A-Fa-f0-9]{64}$')
        fail_msg: "Cần release_id an toàn, URL HTTPS và SHA-256 hợp lệ"

  tasks:
    - name: Tạo các thư mục lưu artifact và release
      ansible.builtin.file:
        path: "{{ item }}"
        state: directory
        owner: root
        group: root
        mode: "0755"
      loop:
        - "{{ app_home }}/artifacts"
        - "{{ app_home }}/releases"

    - name: Đọc symlink release đang hoạt động
      ansible.builtin.stat:
        path: "{{ current_path }}"
        follow: false
      register: current_state

    - name: Không ghi đè current nếu đó là thư mục thật
      ansible.builtin.assert:
        that:
          - not (current_state.stat.exists | default(false)) or
            (current_state.stat.islnk | default(false))
        fail_msg: "current phải là symlink hoặc chưa tồn tại"

    - name: Ghi nhận bản trước để có thể khôi phục
      ansible.builtin.set_fact:
        previous_release: "{{ current_state.stat.lnk_source | default('') }}"

    - name: Kiểm tra bản trước thuộc vùng release được quản lý
      ansible.builtin.assert:
        that:
          - previous_release == '' or
            (previous_release is match('^/opt/myapp/releases/[A-Za-z0-9._-]+$'))
        fail_msg: "Không rollback tới đường dẫn ngoài releases/"

    - name: Kiểm tra thư mục bản trước còn tồn tại
      ansible.builtin.stat:
        path: "{{ previous_release }}"
      register: previous_release_state
      when: previous_release | length > 0

    - name: Chỉ dùng thư mục bản trước hợp lệ để khôi phục
      ansible.builtin.assert:
        that:
          - previous_release_state.stat.isdir | default(false)
        fail_msg: "Không tìm thấy thư mục release trước để quay lui"
      when: previous_release | length > 0

    - name: Tải artifact và kiểm tra SHA-256
      ansible.builtin.get_url:
        url: "{{ artifact_url }}"
        dest: "{{ artifact_path }}"
        checksum: "sha256:{{ artifact_sha256 }}"
        owner: root
        group: root
        mode: "0644"

    - name: Tạo thư mục release độc lập
      ansible.builtin.file:
        path: "{{ release_path }}"
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Giải nén artifact lên release mới
      ansible.builtin.unarchive:
        src: "{{ artifact_path }}"
        dest: "{{ release_path }}"
        remote_src: true
        creates: "{{ release_path }}/bin/server"

    - name: Kiểm tra entrypoint trong artifact
      ansible.builtin.stat:
        path: "{{ release_path }}/bin/server"
      register: server_entry

    - name: Đảm bảo artifact có file thực thi dự kiến
      ansible.builtin.assert:
        that:
          - server_entry.stat.isreg | default(false)
          - server_entry.stat.executable | default(false)
        fail_msg: "Artifact thiếu bin/server hoặc không có quyền thực thi"

    - name: Chuyển release và khôi phục nếu kiểm tra thất bại
      when: previous_release != release_path
      block:
        - name: Trỏ current sang release mới
          ansible.builtin.file:
            src: "{{ release_path }}"
            dest: "{{ current_path }}"
            state: link
            force: true

        - name: Khởi động dịch vụ trên release mới
          ansible.builtin.systemd_service:
            name: myapp
            state: restarted

        - name: Chờ endpoint health của host đạt yêu cầu
          ansible.builtin.uri:
            url: http://127.0.0.1:8080/health
            status_code: 200
          register: app_health
          until: app_health.status | default(0) == 200
          retries: 10
          delay: 3

      rescue:
        - name: Khôi phục symlink khi còn release trước
          ansible.builtin.file:
            src: "{{ previous_release }}"
            dest: "{{ current_path }}"
            state: link
            force: true
          when: previous_release | length > 0

        - name: Khởi động lại dịch vụ sau khi khôi phục
          ansible.builtin.systemd_service:
            name: myapp
            state: restarted
          when: previous_release | length > 0

        - name: Xác nhận health sau khi quay về bản trước
          ansible.builtin.uri:
            url: http://127.0.0.1:8080/health
            status_code: 200
          register: restored_health
          until: restored_health.status | default(0) == 200
          retries: 10
          delay: 3
          when: previous_release | length > 0

        - name: Báo lỗi triển khai để pipeline dừng
          ansible.builtin.fail:
            msg: >-
              Release {{ release_id }} thất bại trên {{ inventory_hostname }}.
              Đã cố phục hồi bản trước nếu có; cần xác nhận health và
              tương thích dữ liệu trước khi tiếp tục.

    - name: Kiểm tra lại health khi host đã ở release mục tiêu
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200
      register: final_health
      until: final_health.status | default(0) == 200
      retries: 10
      delay: 3
```

**Giải thích những điểm quan trọng:**

- `serial: 1` triển khai từng host để giảm ảnh hưởng khi một bản mới có lỗi. Với hệ thống có load balancer, cần tích hợp **drain connection**, chờ request đang xử lý hoàn tất và đưa host trở lại pool khi kiểm tra đạt.
- `assert` kiểm tra định dạng đầu vào, tránh đường dẫn `release_id` không an toàn và phát hiện thiếu SHA-256 trước khi bắt đầu triển khai. Dự án thực tế có thể thêm bước xác minh chữ ký artifact và dependency.
- `get_url` với `checksum` bảo đảm file tải về khớp digest mà pipeline chấp nhận. `unarchive` giải nén từ file trên host; `creates` giúp tránh giải nén lại khi đã có entrypoint, nhưng **không chứng minh mọi tệp trong thư mục release còn nguyên vẹn**. Với yêu cầu cao, kiểm tra manifest từng tệp và cấm sửa release sau khi tạo.
- `stat` ghi nhận bản đang chạy qua `current` trước khi chuyển. `rescue` chỉ được gọi khi có lỗi trong phần chuyển symlink, restart hoặc health. Lỗi tải/gỡ nén trước đó không làm thay đổi `current` nên không cần rollback.
- `previous_release != release_path` tránh restart không cần thiết nếu host đã ở đúng phiên bản. Bước cuối vẫn kiểm tra health của host đó.
- `rescue` cố trỏ lại bản cũ và restart, sau đó **chủ động báo thất bại**, để hệ thống triển khai không hiểu nhầm lỗi đã được khôi phục là rollout thành công.
- Phần `rescue` còn kiểm tra health của bản được phục hồi; nếu bản trước cũng không khỏe, play tiếp tục báo lỗi để đội vận hành xử lý, không tuyên bố rollback thành công.
- Ở lần cài **đầu tiên**, `previous_release` rỗng nên chưa có artifact nào để quay lui. Cần có quy trình xử lý thất bại ban đầu, thay vì giả định rollback luôn khả dụng.

**Giới hạn của ví dụ:** đoạn playbook này **không chạy database migration**. Việc cho phép chuyển sang một release đã phải được kiểm tra ở bước tiền triển khai: schema, dữ liệu và API phải tương thích. Đồng thời, kiểm tra HTTP trên `127.0.0.1` chỉ xác nhận dịch vụ cục bộ trả `200`; không thay thế kiểm tra từ load balancer, luồng nghiệp vụ thật hoặc telemetry sau triển khai.

### 3.3. Chạy thử và triển khai từng bước

Sau khi thay giá trị thật vào `release.yml`:

```bash
# Kiểm tra cú pháp và nhóm host, không tác động máy đích
ansible-playbook -i inventory.ini deploy.yml -e @release.yml --syntax-check
ansible-playbook -i inventory.ini deploy.yml -e @release.yml --list-hosts

# Chỉ triển khai host canary sau khi đã đạt cổng tương thích dữ liệu
ansible-playbook -i inventory.ini deploy.yml -e @release.yml \
  --limit app01.example.internal

# Đọc health, error rate, latency và nghiệp vụ rồi mới triển khai host còn lại
ansible-playbook -i inventory.ini deploy.yml -e @release.yml \
  --limit app02.example.internal
```

Trên máy thật, nên kết hợp kiểm soát lưu lượng, thời gian quan sát và quy trình phê duyệt theo môi trường. `serial: 1` chỉ giới hạn số host được tác động đồng thời trong một lượt play; nó **không tự thiết lập cổng phê duyệt hoặc đo metric**.

`--check --diff` rất hữu ích với cấu hình khai báo như `file`, `template` hay `service`, nhưng **không thể mô phỏng đầy đủ quy trình rollout**: `get_url` có hành vi giới hạn trong check mode, `unarchive` có thể thiếu dữ liệu cần thiết, và service restart/health không được kiểm chứng như chạy thật. Vì vậy, dùng `--syntax-check` và canary thực tế cho đường triển khai này; kiểm tra riêng những phần cấu hình có hỗ trợ check mode trước khi áp dụng.

## 4. Playbook quay lui thủ công khi bản mới đã chạy một thời gian

Cơ chế `rescue` phát hiện lỗi ngay lúc triển khai. Tuy nhiên, lỗi nghiệp vụ có thể chỉ xuất hiện sau nhiều phút, giờ hoặc một đợt traffic thực tế. Khi ấy cần playbook **rollback chủ động**, với release đích đã được duyệt và biết rõ tương thích dữ liệu.

**`rollback.yml`**:

```yaml
---
- name: Quay lại artifact đã được phê duyệt
  hosts: app
  become: true
  serial: 1

  vars:
    app_home: /opt/myapp
    rollback_path: "{{ app_home }}/releases/{{ rollback_release_id }}"

  pre_tasks:
    - name: Kiểm tra tên release cần khôi phục
      ansible.builtin.assert:
        that:
          - rollback_release_id is defined
          - rollback_release_id is match('^[A-Za-z0-9][A-Za-z0-9._-]*$')
        fail_msg: "Thiếu rollback_release_id hoặc release không hợp lệ"

    - name: Kiểm tra thư mục release đích tồn tại
      ansible.builtin.stat:
        path: "{{ rollback_path }}"
      register: rollback_target

    - name: Không quay lui vào release không có trên host
      ansible.builtin.assert:
        that:
          - rollback_target.stat.isdir | default(false)
        fail_msg: "Release rollback chưa tồn tại trên host"

  tasks:
    - name: Trỏ current về bản đã phê duyệt
      ansible.builtin.file:
        src: "{{ rollback_path }}"
        dest: "{{ app_home }}/current"
        state: link
        force: true

    - name: Khởi động lại ứng dụng sau rollback
      ansible.builtin.systemd_service:
        name: myapp
        state: restarted

    - name: Xác nhận ứng dụng cũ hoạt động
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200
      register: rollback_health
      until: rollback_health.status | default(0) == 200
      retries: 10
      delay: 3
```

Ví dụ quay về `2026.11.30.4` trên một host:

```bash
ansible-playbook -i inventory.ini rollback.yml \
  -e rollback_release_id=2026.11.30.4 \
  --limit app01.example.internal
```

Bộ phận triển khai phải xác minh **release ID này thực sự tương ứng với artifact đã được kiểm tra**, thay vì chỉ tin vào thư mục có cùng tên. Ví dụ trên giả định release directory bất biến và chỉ chứa nội dung đã được tạo từ nguồn tin cậy. Trong production, cần lưu manifest/checksum, kiểm tra trạng thái và ghi lại quyết định rollback trong hệ thống triển khai.

**Không tự chạy rollback chỉ vì health check không đạt** khi chưa biết database có còn tương thích: việc đổi binary có thể đưa ứng dụng về trạng thái còn nguy hiểm hơn. Đường quay lui phải được cho phép bởi bảng tương thích và chính sách phát hành.

## 5. Tương thích dữ liệu quyết định rollback có an toàn hay không

Phần lớn sự cố rollback khó nhất xuất hiện khi bản mới đã **thay schema hoặc tạo dữ liệu mới**. Ta cần phân biệt ba loại tương thích:

- **Tương thích ngược (*backward compatibility*):** schema/dữ liệu sau nâng cấp vẫn được ứng dụng cũ đọc/ghi đúng theo phạm vi được cam kết.
- **Tương thích xuôi (*forward compatibility*):** ứng dụng mới có thể chạy với schema/dữ liệu của trạng thái trước đó trong khoảng thời gian triển khai yêu cầu.
- **Tương thích khi chạy hỗn hợp (*mixed-version compatibility*):** bản cũ và bản mới có thể cùng phục vụ trong giai đoạn canary hoặc rolling deployment mà không làm hỏng dữ liệu hay phá giao thức.

Với kiến trúc hai tầng app/database, có thể xây **ma trận tương thích được kiểm chứng** trước khi mở rộng rollout.

Giả sử:

- `A1`: ứng dụng cũ, đọc cột `customers.display_name`.
- `A2`: ứng dụng mới, có thể đọc cột cũ và cột mới, đồng thời ghi đủ dữ liệu cho `A1` trong thời gian rollback.
- `S1`: schema cũ, chỉ có `display_name`.
- `S2`: schema mở rộng, giữ `display_name` và thêm `first_name`, `last_name`.
- `S3`: schema đã xóa `display_name` sau khi hoàn tất chuyển đổi.

| Ứng dụng / schema | S1: cũ | S2: mở rộng | S3: đã thu hẹp |
| --- | --- | --- | --- |
| **A1 (cũ)** | Hoạt động như trước. | **Có thể tương thích** nếu thêm cột không phá câu lệnh hoặc quy tắc cũ; cần test. | **Không tương thích** vì cột `display_name` đã bị xóa. |
| **A2 (mới)** | Chỉ tương thích nếu A2 có cơ chế fallback thích hợp; không được mặc định là có. | **Mục tiêu tương thích chính** của release mới. | Có thể tương thích sau khi A2 ngừng dùng cột cũ; cần test. |

**Điểm mấu chốt:** để rollback từ `A2 + S2` về `A1 + S2`, cần bảo đảm A2 **không làm mất hoặc ngừng cập nhật dữ liệu mà A1 cần**. Chỉ giữ nguyên cột `display_name` là chưa đủ nếu dữ liệu mới chỉ ghi vào `first_name` và `last_name`.

Bảng trên là kế hoạch thiết kế, không phải một kết quả kiểm thử đã được chứng minh. Những tình huống thật cần đánh giá query, constraint, ORM, event, job nền, cache và dữ liệu phát sinh.

## 6. Dùng chiến lược expand → migrate → contract

Một cách triển khai migration có khả năng rollback là **mở rộng schema trước**, chuyển ứng dụng và dữ liệu dần dần, rồi chỉ xóa cấu trúc cũ khi chắc chắn không còn bản nào cần đến nó.

```mermaid
flowchart TD
    A["A1 + S1: ổn định"] --> B["Expand: thêm cột, giữ cột cũ"]
    B --> C["A1 + S2: xác minh app cũ còn chạy"]
    C --> D["Đưa A2 vào canary / rolling deployment"]
    D --> E{"A2 khỏe và dữ liệu<br/>tương thích với A1?"}
    E -->|Không| F["Rollback artifact về A1<br/>giữ schema S2"]
    E -->|Có| G["A2 + S2: theo dõi và backfill"]
    G --> H["Hết rollback window, xác nhận không còn A1"]
    H --> I["Contract: loại bỏ cột cũ để thành S3"]
```

### Giai đoạn 1 — Expand: thay đổi cộng thêm

Ví dụ SQL theo cú pháp PostgreSQL:

```sql
ALTER TABLE customers
  ADD COLUMN first_name text,
  ADD COLUMN last_name text;
```

Khi đó `display_name` vẫn tồn tại. Cần kiểm tra index, default, constraint, trigger, thời gian khóa bảng và cách migration vận hành trên kích thước dữ liệu thật.

Không có quy tắc chung nào đảm bảo mọi lệnh `ALTER TABLE` là không gián đoạn. Với bảng lớn, có thể cần migration online, batch/backfill, công cụ riêng hoặc thời gian bảo trì.

### Giai đoạn 2 — Migrate: backfill và dual-read/dual-write

Ứng dụng mới `A2` có thể được thiết kế:

1. **Đọc:** ưu tiên trường mới khi hợp lệ; fallback về `display_name` trong lúc còn dữ liệu cũ.
2. **Ghi:** cập nhật đồng thời định dạng mới và `display_name` để `A1` vẫn đọc được.
3. **Backfill:** xử lý các bản ghi cũ theo từng batch với quy tắc nghiệp vụ đã kiểm tra.
4. **Đo lường:** theo dõi bản ghi thiếu trường mới, sai lệch giữa hai biểu diễn và lỗi truy cập API.

Ví dụ chia tên người dùng từ `display_name` thành `first_name`/`last_name` **không phải phép tách chuỗi đơn giản với mọi ngôn ngữ**. Cần quy tắc nghiệp vụ, trường hợp ngoại lệ, khả năng đối soát và phương án sửa dữ liệu thủ công. Giữ `display_name` đủ tin cậy để ứng dụng cũ hoạt động trong toàn bộ rollback window.

Với ứng dụng sử dụng queue/event, payload của A2 cũng phải được A1 xử lý hoặc bỏ qua **một cách an toàn**, tùy hợp đồng nghiệp vụ. Những dữ liệu được ghi bằng định dạng mới không tương thích có thể phá rollback ngay cả khi bảng SQL vẫn có đủ cột.

### Giai đoạn 3 — Contract: chỉ bỏ cấu trúc cũ sau cửa sổ rollback

Sau khi tất cả instance, worker nền, cron job, consumer và báo cáo đã chuyển sang phiên bản hỗ trợ dữ liệu mới, có thể lên kế hoạch xóa cột cũ:

```sql
-- Chỉ thực hiện sau khi đã xác nhận không còn ứng dụng cần display_name
ALTER TABLE customers DROP COLUMN display_name;
```

Đây là ví dụ **thay đổi có thể làm bản cũ không chạy được**, vì vậy không ghép vào cùng bước rollout artifact A2 nếu vẫn muốn rollback A1. Cửa sổ rollback không chỉ là thời gian giữ file binary: nó là thời gian **hợp đồng dữ liệu cũ vẫn được duy trì**.

Không tự động đưa lệnh `DROP COLUMN` vào `rescue` hay playbook rollback. Nếu migration đã xóa hoặc biến đổi dữ liệu, chỉ đổi schema ngược lại có thể không phục hồi được dữ liệu cũ; việc khôi phục database đòi hỏi backup/point-in-time recovery và đánh giá RPO/RTO riêng.

## 7. Cổng đánh giá tương thích trước khi chuyển artifact

Đội phát hành có thể yêu cầu một **compatibility gate** có bằng chứng kiểm thử trước khi Ansible cập nhật `current`.

| Hạng mục | Câu hỏi kiểm tra | Bằng chứng nên có |
| --- | --- | --- |
| **Schema SQL/NoSQL** | A1 và A2 có chạy với schema hiện tại? Migration có phá cột/index/constraint cũ? | Integration test theo từng cặp app/schema, migration review. |
| **Dữ liệu được ghi mới** | A1 có đọc và sửa dữ liệu do A2 tạo? A2 có còn giữ field cũ cần thiết? | Round-trip test, dual-write audit, dữ liệu mẫu. |
| **Rolling deployment** | A1 và A2 có cùng chạy sau load balancer? | Kiểm thử API, session, auth, backward-compatible events. |
| **Queue và background worker** | Consumer cũ xử lý message mới ra sao? Job nào sẽ còn chạy sau rollback? | Contract tests, dead-letter monitoring, cơ chế idempotent. |
| **Cache/session** | A1 có đọc session do A2 ghi? Có cách vô hiệu hóa an toàn? | Test phiên bản payload, cache key/version, kế hoạch chuyển đổi. |
| **Runtime và OS** | Artifact cũ còn chạy trên phiên bản Java/Python/system library hiện tại? | Smoke test trên image/host tương ứng. |
| **Bí mật và cấu hình** | Secret, API key và endpoint cũ còn hợp lệ không? | Thử staging với secret manager, kiểm tra không lộ bản rõ trong log. |
| **Khả năng khôi phục dữ liệu** | Nếu schema đã phá tương thích, có backup và RPO/RTO phù hợp không? | Kết quả diễn tập restore, kế hoạch xử lý ghi mới sau snapshot. |

Bài kiểm thử quan trọng nhất là: **triển khai A2 lên schema được mở rộng, cho A2 ghi dữ liệu, sau đó chạy lại A1 và thực hiện luồng nghiệp vụ thật**. Nếu chỉ test A1 với bản sao database từ *trước* khi A2 chạy, ta chưa kiểm tra được dữ liệu mới khiến rollback thất bại như thế nào.

### Các trạng thái quyết định triển khai

- **GO:** artifact mới đã xác minh; phiên bản trước sẵn sàng; ma trận tương thích và kiểm tra trên dữ liệu sau migration đạt; kế hoạch canary/giám sát đã có.
- **HOLD:** chưa có bằng chứng tương thích dữ liệu hoặc có thành phần không kiểm tra được; chưa được phép dựa vào rollback tự động.
- **NO ROLLBACK PATH:** đã thực hiện migration phá tương thích hoặc mất artifact trước. Khi gặp lỗi cần chọn *roll forward*, sửa lỗi tại chỗ, restore dữ liệu hoặc điều phối gián đoạn dịch vụ theo kế hoạch khôi phục, chứ không chỉ chuyển symlink.

Các trạng thái trên là **quy ước ra quyết định vận hành**, không phải tính năng sẵn có của `ansible-playbook`. Có thể hiện thực chúng thành approval gate trong CI/CD.

## 8. Mô hình rollback qua nhiều host

Một cụm ứng dụng có thể đang chạy nhiều phiên bản trong thời gian canary:

```text
Load balancer
   ├── app01 : A2  (canary)
   ├── app02 : A1
   └── app03 : A1
Database    : S2  (expand schema)
```

Trước khi mở rộng A2, cần xác nhận **A1 và A2 cùng tương thích S2**. Nếu app01 lỗi và quay về A1, database **vẫn ở S2**, đây là kết quả được thiết kế trước thay vì tự rollback schema.

Khi roll out:

1. Chuẩn bị artifact ở nơi có thể tải từ tất cả host và kiểm tra checksum.
2. Áp dụng migration mở rộng tương thích trước khi chuyển traffic sang A2, với job database độc lập và có kiểm soát.
3. Deploy A2 đến một host canary, loại host khỏi load balancer hoặc giảm traffic theo cơ chế thích hợp.
4. Chờ health lẫn chỉ số lỗi, latency, request nghiệp vụ, truy cập DB và queue lag.
5. Nếu bất thường, dừng rollout; khi tương thích dữ liệu đã được xác nhận, chuyển host canary về A1 bằng artifact đã giữ lại.
6. Khi canary đạt, tiếp tục theo lô nhỏ; đảm bảo những host còn A1 vẫn sử dụng được dữ liệu A2 ghi.
7. Chỉ sau rollback window và kiểm thử mới quyết định thực hiện bước contract.

Nếu ứng dụng sử dụng state trong RAM, session gắn host, websocket hoặc giao dịch dài, **restart mỗi host chưa chắc an toàn** dù chỉ triển khai một host mỗi lượt. Cần điều phối graceful shutdown, readiness, connection draining và thiết kế lưu state dùng chung.

`serial: 1` không tự động rollback toàn cụm nếu bản mới lỗi trên một host sau khi đã hoàn tất host khác. Pipeline phải có thông tin **release hiện tại theo từng host**, chính sách dừng/khôi phục và ghi nhận kết quả trong lúc triển khai. Với cluster lớn, có thể mở rộng quy tắc `serial` theo số lượng hoặc phần trăm sau khi đo được năng lực dự phòng.

## 9. Giới hạn của Ansible check mode, blocks và handlers

Các cơ chế của Ansible hỗ trợ rollback theo nhiều cách nhưng cần hiểu rõ phạm vi:

| Cơ chế | Giúp được gì? | Giới hạn |
| --- | --- | --- |
| `--syntax-check` | Bắt lỗi cấu trúc playbook, nạp role, tham chiếu cơ bản. | Không chứng minh artifact tải được, app chạy hay schema tương thích. |
| `--check --diff` | Dự đoán thay đổi cấu hình của module có hỗ trợ. | Không mô phỏng được toàn bộ deploy, database write hoặc health thật. |
| `block/rescue` | Xử lý lỗi task trên host và chạy chuỗi phục hồi. | Không tự hoàn tác dữ liệu hay side effect; rollback cũng có thể thất bại. |
| `register` / `assert` | Kiểm tra checksum, file, health và điều kiện trước khi chuyển trạng thái. | Chỉ đánh giá được điều kiện được khai báo; health HTTP 200 chưa đủ chứng minh nghiệp vụ. |
| `serial` / `--limit` | Điều tiết phạm vi và số host đang thay đổi. | Không quản lý load balancer, user traffic hoặc approval nếu chưa tích hợp. |
| `handlers` | Restart/reload khi cấu hình thay đổi, giảm thao tác dư. | Không tự tạo chiến lược rollback; handler mặc định chạy tại các thời điểm xác định của play. |
| **Ansible Vault** | Bảo vệ secret khi lưu trong repository. | Không ngăn lộ secret sau khi giải mã nếu task/log xử lý sai. |

Không nên thực hiện database migration phá hủy trực tiếp trong cùng khối `block` mà dùng `rescue` để “chạy SQL ngược”. Khi dữ liệu đã bị mất hoặc được ứng dụng ghi theo schema mới, phép đảo ngược có thể không an toàn và thường cần quyết định thủ công từ người sở hữu dữ liệu.

## 10. Sự cố điển hình và hướng xử lý

**Tình huống 1 — Bản mới không khởi động sau chuyển symlink.** Kiểm tra systemd logs, quyền thực thi, thư viện cần thiết, cấu hình và endpoint health. Nếu database tương thích bản cũ, khôi phục symlink và restart; xác nhận dịch vụ cũ thực sự hoạt động. Giữ lại file log để điều tra thay vì xóa release lỗi ngay.

**Tình huống 2 — Bản mới chạy nhưng làm thay đổi dữ liệu theo định dạng lạ.** Dừng rollout và ghi nhận phạm vi dữ liệu đã bị ảnh hưởng. Không tự rollback chỉ dựa trên health; thử lại A1 với dữ liệu đã được A2 ghi. Nếu A1 không tương thích, ưu tiên hotfix/roll forward hoặc phương án phục hồi dữ liệu được phê duyệt.

**Tình huống 3 — Bản cũ đã bị xóa khỏi host.** Lấy lại đúng artifact bất biến từ kho với checksum đã ghi nhận, xác nhận runtime và kiểm thử trước khi dùng làm đích rollback. Không sử dụng một archive bất kỳ có cùng tên release khi chưa kiểm chứng.

**Tình huống 4 — Một số host ở A1, một số ở A2.** Kiểm tra trạng thái từng host, tương thích với schema và message hiện tại, sau đó quyết định hoàn tất rollout hay quay các host A2 về A1. Ghi nhận tập host cụ thể; tránh giả định tất cả máy ở cùng phiên bản vì playbook đã kết thúc thành công một lần.

**Tình huống 5 — Database migration không thể đảo ngược.** Bản cũ có thể không còn đường chạy an toàn. Cần đánh giá backup, point-in-time restore, mất mát dữ liệu có thể xảy ra (RPO), thời gian phục hồi (RTO), kết nối của các dịch vụ khác và hậu quả khôi phục toàn bộ database về một mốc cũ. Đây là bài toán khôi phục dữ liệu, không phải rollback artifact thuần túy.

**Tình huống 6 — CI báo thành công nhưng người dùng vẫn lỗi.** Health check tại localhost chỉ có thể chứng minh mức sẵn sàng rất hẹp. Mở rộng kiểm tra đến traffic qua load balancer, authentication, chức năng chính, database queries, queue consumers và chỉ số lỗi để phát hiện vấn đề thực tế.

## 11. Checklist trước khi triển khai và diễn tập rollback

- [ ] Mỗi artifact có release ID, nguồn tải đáng tin cậy, checksum/chữ ký và metadata commit rõ ràng.
- [ ] Mỗi host giữ lại release trước đã được xác nhận ổn định; quyền truy cập, dung lượng và đường dẫn đã được kiểm tra.
- [ ] Cấu hình và bí mật được quản lý riêng, không lẫn với thư mục artifact bất biến.
- [ ] Playbook triển khai dùng `serial`/`--limit`, health checks và cơ chế dừng rollout khi lỗi.
- [ ] Đã diễn tập rollback trên môi trường thử nghiệm với chính dữ liệu **đã được phiên bản mới ghi**, không chỉ với snapshot cũ.
- [ ] Có ma trận app/schema và chính sách giữ định dạng cũ trong toàn bộ rollback window.
- [ ] Migration mở rộng được tách khỏi migration thu hẹp/phá hủy; bước contract chỉ chạy sau khi không còn bản cũ cần dữ liệu đó.
- [ ] Đã kiểm tra API, queue, session, cache và worker nền khi A1/A2 chạy đồng thời.
- [ ] Có thông tin release theo từng host và cách khôi phục một phần cụm mà không gây lỗi chéo.
- [ ] Có số liệu sức khỏe dịch vụ, lỗi nghiệp vụ, latency và kế hoạch điều phối load balancer.
- [ ] Có quy trình lưu log, giữ bằng chứng, phân công người quyết định và phê duyệt khôi phục dữ liệu nếu cần.
- [ ] Sau rollout hoặc rollback, kiểm tra lại trạng thái thực trên host thay vì tin vào kết quả thay đổi symlink đơn lẻ.

Quay lui artifact bằng Ansible có thể được thiết kế thành những bước rõ ràng và có thể diễn tập: chuẩn bị bản build bất biến, xác minh, chuyển phiên bản, kiểm tra sức khỏe và phục hồi bản trước khi cần. Tuy nhiên, **khả năng quay lui an toàn chỉ tồn tại nếu hợp đồng dữ liệu tiếp tục được duy trì**. Vì vậy, quy trình phát hành cần gắn việc quản lý artifact với đánh giá tương thích schema, dữ liệu, queue và API, thay vì coi lệnh chuyển phiên bản là toàn bộ phương án phục hồi.

### Tài liệu chính thức

- [Ansible — Blocks, rescue và always](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html)
- [Ansible — Controlling playbook execution: serial và rolling updates](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — ansible.builtin.get_url](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/get_url_module.html)
- [Ansible — ansible.builtin.unarchive](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/unarchive_module.html)
- [Ansible — ansible.builtin.file](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html)
- [Ansible — ansible.builtin.uri](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html)
- [Ansible — Check mode và diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
