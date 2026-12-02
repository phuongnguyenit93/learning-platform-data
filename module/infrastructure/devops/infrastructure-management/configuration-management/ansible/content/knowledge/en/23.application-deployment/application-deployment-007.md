# Thực hiện rolling deployment với `serial` và kiểm tra sức khỏe

## 1. Bài toán: cập nhật ứng dụng mà vẫn giữ dịch vụ phục vụ người dùng

Khi vận hành nhiều máy ứng dụng, nếu đồng thời dừng hoặc khởi động lại toàn bộ dịch vụ để phát hành phiên bản mới, người dùng có thể gặp lỗi hoặc mất kết nối. **Rolling deployment** (triển khai cuốn chiếu) chia các máy thành nhiều đợt, cập nhật và xác nhận sức khỏe của đợt hiện tại rồi mới tiếp tục đợt kế tiếp. Ansible cung cấp từ khóa `serial` để thực hiện cách này.

Ví dụ, hệ thống `catalog` có bốn máy `app-01`, `app-02`, `app-03`, `app-04` cùng xử lý yêu cầu phía sau load balancer (LB). Nếu cùng khởi động lại cả bốn, dịch vụ có thể ngừng phục vụ. Với `serial: 1`, Ansible lần lượt xử lý một máy, cho phép ba máy còn lại tiếp tục nhận lưu lượng **nếu LB, năng lực dự phòng và phụ thuộc hệ thống đã được cấu hình phù hợp**.

Trong module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, bài học này nối các kiến thức inventory, kết nối đến máy đích, playbook, module, biến Jinja2, roles và kiểm tra thay đổi trước khi chạy để xây dựng một quy trình triển khai nhiều máy nhất quán.

Sau bài học, bạn có thể:

- Giải thích cách `serial` tạo các batch và phân biệt nó với `forks`, `throttle`, `strategy`.
- Viết playbook phát hành theo đợt, lưu phiên bản trước, triển khai phiên bản mới và kiểm tra readiness.
- Dùng `ansible.builtin.uri`, `ansible.builtin.wait_for` cùng `until`/`retries`/`delay` để chờ ứng dụng sẵn sàng.
- Thiết kế rollback, dừng triển khai khi lỗi, cô lập máy lỗi và tích hợp quy trình drain/rejoin load balancer.
- Đọc đúng kết quả `--syntax-check`, `--check`, `--diff` và theo dõi rollout bằng thông tin kiểm chứng được.

> **Điều kiện cần nhớ:** `serial` là cơ chế *điều phối thứ tự triển khai*, không phải bảo đảm “zero downtime”. Để tránh gián đoạn còn cần đủ máy đang khỏe, load balancer biết loại máy đang bảo trì khỏi pool, health check đúng nghĩa readiness, và bản mới tương thích với các bản còn chạy.

## 2. Cơ chế `serial`: hoàn thành một đợt rồi mới sang đợt khác

Theo mặc định, chiến lược `linear` của Ansible xử lý từng task trên các host trong play trước khi chuyển sang task tiếp theo. `serial` giới hạn **tập host tham gia trong một đợt**; Ansible hoàn thành play cho batch hiện tại trước khi bắt đầu batch mới.

```yaml
---
- name: Minh họa chia batch
  hosts: app_servers
  gather_facts: false
  strategy: linear
  serial: 2
  tasks:
    - name: Xem host được xử lý
      ansible.builtin.debug:
        msg: "Dang xu ly {{ inventory_hostname }}"
```

Giả sử inventory có 5 host được Ansible chọn theo thứ tự `app-01` đến `app-05`:

| Đợt | Host trong batch | Khi nào chuyển đợt? |
| --- | --- | --- |
| 1 | `app-01`, `app-02` | Khi các task của batch 1 hoàn tất hoặc play dừng theo chính sách lỗi |
| 2 | `app-03`, `app-04` | Sau batch 1 |
| 3 | `app-05` | Sau batch 2 |

Các dạng `serial` thông dụng:

```yaml
# Một máy mỗi đợt: thận trọng và dễ kiểm soát
serial: 1

# Hai máy mỗi đợt
serial: 2

# Một phần tư số host trong play mỗi đợt
serial: "25%"

# Canary một host, sau đó hai host, rồi toàn bộ phần còn lại
serial:
  - 1
  - 2
  - "100%"
```

Các khối trên minh họa **các lựa chọn thay thế**, không đặt chung vào một play. `serial` có thể là số nguyên, phần trăm hoặc danh sách kích thước theo từng đợt. Khi dùng phần trăm nhỏ, Ansible vẫn chọn ít nhất một host trong một batch.

### `serial` khác gì `forks` và `throttle`?

| Tùy chọn | Điều khiển | Tác động với rolling deployment |
| --- | --- | --- |
| `serial` | Số host trong batch của play | Quyết định phạm vi cần cập nhật/kiểm tra trước khi chuyển đợt |
| `forks` hoặc `-f` | Số worker/connection mà controller có thể xử lý đồng thời | Điều chỉnh năng lực song song; không thay `serial` |
| `throttle` | Số host đồng thời cho một task/block cụ thể | Hữu ích để hạn chế một thao tác nặng hoặc API bị rate limit |
| `strategy: linear` | Các task cùng tiến theo từng bước giữa các host hiện tại | Dễ lý giải điểm kiểm tra trước khi chuyển đợt |
| `strategy: free` | Các host có thể tiến qua task nhanh chậm khác nhau | Không phù hợp nếu quy trình cần mọi host cùng đợt đi qua từng cổng kiểm tra đồng bộ |

Một rủi ro ít được chú ý: `run_once: true` với `serial` thường chạy **một lần cho mỗi batch**, không phải một lần duy nhất cho toàn bộ lần triển khai. Do đó, migration cơ sở dữ liệu hoặc một tác vụ toàn hệ thống chỉ nên chạy trong **play riêng trước rolling rollout** hoặc được điều kiện hóa cẩn thận. Không đưa migration không lặp lại được vào play `serial` rồi mặc định nó sẽ thực hiện một lần.

## 3. Chọn batch dựa trên năng lực chịu tải

Việc một máy còn phục vụ không có nghĩa ứng dụng đủ sức chịu lưu lượng khi máy khác được cập nhật. Có thể ước lượng giới hạn đợt như sau:

\[
(N - B - F)\times C \geq L
\]

Trong đó:

- \(N\): số máy có thể phục vụ trong cụm trước khi triển khai.
- \(B\): số máy tối đa bị rút khỏi phục vụ trong batch đang cập nhật.
- \(F\): số máy dự phòng dành cho sự cố độc lập ngoài batch, nếu chính sách yêu cầu.
- \(C\): năng lực xử lý an toàn ước lượng của một máy đang khỏe (ví dụ request/giây).
- \(L\): tải đỉnh cần đáp ứng trong suốt thời gian triển khai.

Ví dụ, cụm có 5 máy, mỗi máy xử lý an toàn 300 request/giây, tải đỉnh 900 request/giây. Với `serial: 1` và dự phòng thêm một máy sự cố độc lập, còn \((5-1-1)\times300=900\), vừa đạt mức tải đặt ra. Với `serial: 2`, còn \((5-2-1)\times300=600\), không đáp ứng yêu cầu. Đây chỉ là **mô hình sơ bộ**: độ trễ, kết nối giữ lâu, cache chưa warm, cân bằng tải không đều và các phụ thuộc database có thể làm công suất thật thấp hơn.

Hãy chọn `serial` nhỏ khi triển khai ảnh hưởng hệ thống quan trọng, bắt đầu bằng một máy canary và chỉ tăng kích thước batch sau khi đã có số liệu về tải, readiness, thời gian khởi động và khả năng rollback.

## 4. Ba lớp kiểm tra sức khỏe

Một triển khai chỉ nên tiếp tục khi bản mới **sẵn sàng nhận yêu cầu thực tế**, không chỉ khi tiến trình đã chạy.

| Lớp kiểm tra | Kiểm tra điều gì? | Ví dụ | Hạn chế |
| --- | --- | --- | --- |
| Tiến trình/cổng | Service đang chạy và lắng nghe | `systemctl is-active`, `wait_for` đến cổng TCP | Port mở không chứng minh ứng dụng đã sẵn sàng |
| Readiness nội bộ | Ứng dụng đã nạp cấu hình và các phụ thuộc thiết yếu sẵn sàng | HTTP `GET /ready` trả `200` | Truy cập từ loopback không xác nhận đường đi qua mạng/LB |
| Readiness bên ngoài | Controller hoặc LB có thể thực sự truy cập backend | HTTP đến địa chỉ backend, kết quả pool health check | Cần endpoint, mạng và chính sách xác thực tương ứng |

Nên phân biệt **liveness** (ứng dụng còn hoạt động) với **readiness** (ứng dụng đủ điều kiện phục vụ traffic). Ví dụ `/health/live` có thể trả `200` ngay sau khi JVM khởi động, còn `/ready` chỉ trả `200` khi kết nối database, cache hoặc bước warm-up quan trọng đã sẵn sàng.

Với `ansible.builtin.uri`, có thể chờ readiness bằng:

```yaml
- name: Chờ endpoint readiness trả HTTP 200
  ansible.builtin.uri:
    url: "http://127.0.0.1:8080/ready"
    method: GET
    status_code: [200]
    timeout: 4
  register: readiness
  until: readiness.status | default(0) == 200
  retries: 12
  delay: 5
```

Lệnh này được thực thi trên **host đích** theo mặc định; `127.0.0.1` là loopback của máy đó. Ansible sẽ thử lại khi endpoint chưa sẵn sàng theo điều kiện `until`, sau đó báo lỗi nếu không đạt. Giới hạn thời gian thực tế còn phụ thuộc timeout của mỗi lần thử; `retries: 12` và `delay: 5` không phải cam kết chính xác một thời gian chờ tổng cố định.

Nếu muốn kiểm tra từ controller:

```yaml
- name: Kiểm tra backend từ controller
  ansible.builtin.uri:
    url: "http://{{ ansible_host | default(inventory_hostname) }}:8080/ready"
    method: GET
    status_code: [200]
    timeout: 4
  delegate_to: localhost
  become: false
```

Chỉ dùng cách này khi backend thực sự mở cổng đến controller và endpoint cho phép kiểm tra bằng HTTP. Trong môi trường dùng TLS, mTLS hoặc chỉ cho phép LB truy cập backend, hãy thay URL, chứng chỉ và vị trí thực thi cho đúng thực tế; không tắt kiểm tra chứng chỉ để tránh lỗi tạm thời.

## 5. Chuẩn bị mô hình triển khai có thể thử nghiệm

Ví dụ dưới đây minh họa ứng dụng Java `catalog` trên Linux với service systemd đã được cấu hình. Bản phát hành được lưu dưới thư mục riêng:

```text
/opt/catalog/
├── current -> /opt/catalog/releases/2026.11.28-1
└── releases/
    ├── 2026.11.28-1/
    │   └── catalog.jar
    └── 2026.12.01-1/
        └── catalog.jar
```

Ứng dụng được quản lý bằng một systemd unit (đã cài đặt trước quá trình rolling deployment), ví dụ:

```ini
[Unit]
Description=Catalog application
After=network-online.target

[Service]
Type=simple
User=catalog
Group=catalog
WorkingDirectory=/opt/catalog/current
ExecStart=/usr/bin/java -jar /opt/catalog/current/catalog.jar
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Trong ví dụ này, nhóm/người dùng `catalog` và Java runtime phải có sẵn, service đã được `systemctl daemon-reload` và kích hoạt theo quy trình cài đặt nền tảng. Artifact JAR phải trả HTTP `200` ở `/ready` khi thực sự sẵn sàng. **Playbook rolling giả định `current` đang là symlink tới một phiên bản hoạt động tốt.** Lần triển khai đầu tiên hoặc cài đặt lại máy mới là một quy trình bootstrap khác; không dùng logic rollback khi chưa có phiên bản cũ.

### 5.1. Inventory mẫu

`inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    app_servers:
      hosts:
        app-01:
          ansible_host: 192.0.2.11
        app-02:
          ansible_host: 192.0.2.12
        app-03:
          ansible_host: 192.0.2.13
        app-04:
          ansible_host: 192.0.2.14
```

Địa chỉ `192.0.2.0/24` là địa chỉ dành cho tài liệu, cần thay bằng DNS/IP thật. Inventory production có thể dùng một tệp khác với cùng nhóm `app_servers` nhưng danh sách host riêng. Không vô tình nạp chung staging và production nếu không chủ đích.

### 5.2. Biến dùng chung cho nhóm ứng dụng

Tệp `group_vars/app_servers.yml` cạnh playbook:

```yaml
---
app_service: catalog.service
app_root: /opt/catalog
app_port: 8080
app_ready_path: /ready
app_release: "2026.12.01-1"
```

Ứng dụng được build trong pipeline và đặt thành `artifacts/catalog-2026.12.01-1.jar` trên controller trước khi chạy playbook. Khi dùng ở thực tế, hãy xác thực artifact, commit hoặc image được phê duyệt; **không tái sử dụng tên phiên bản cho artifact khác nội dung**.

## 6. Playbook rolling deployment đầy đủ: cập nhật, kiểm tra và rollback

Tệp `rolling.yml` minh họa trường hợp **chưa tích hợp load balancer**. Nó phù hợp làm bài thực hành trên staging và là lõi triển khai có thể gắn thêm quy trình drain/rejoin ở mục 7.

```yaml
---
- name: Rolling deployment cho catalog
  hosts: app_servers
  become: true
  gather_facts: false
  strategy: linear
  serial: 1
  any_errors_fatal: true

  vars:
    release_dir: "{{ app_root }}/releases/{{ app_release }}"
    release_artifact: "{{ playbook_dir }}/artifacts/catalog-{{ app_release }}.jar"

  pre_tasks:
    - name: Kiểm tra tên phiên bản được phép dùng trong đường dẫn
      ansible.builtin.assert:
        that:
          - app_release is match('^[A-Za-z0-9][A-Za-z0-9._-]*$')
          - app_port | int >= 1
          - app_port | int <= 65535
        fail_msg: "Phiên bản hoặc cổng ứng dụng không hợp lệ"

    - name: Kiểm tra artifact có trên controller
      ansible.builtin.stat:
        path: "{{ release_artifact }}"
        checksum_algorithm: sha256
      delegate_to: localhost
      become: false
      register: local_artifact

    - name: Dừng nếu artifact chưa tồn tại
      ansible.builtin.assert:
        that:
          - local_artifact.stat.isreg | default(false)
        fail_msg: "Không tìm thấy artifact được phê duyệt trên controller"

  tasks:
    - name: Đọc phiên bản đang được phục vụ
      ansible.builtin.stat:
        path: "{{ app_root }}/current"
        follow: false
      register: current_link

    - name: Yêu cầu có phiên bản trước để rollback
      ansible.builtin.assert:
        that:
          - current_link.stat.islnk | default(false)
          - current_link.stat.lnk_source is defined
        fail_msg: "Cần bootstrap host trước khi chạy rolling deployment"

    - name: Xác nhận artifact của phiên bản trước còn tồn tại
      ansible.builtin.stat:
        path: "{{ current_link.stat.lnk_source }}/catalog.jar"
      register: previous_artifact

    - name: Dừng nếu thiếu artifact có thể rollback
      ansible.builtin.assert:
        that:
          - previous_artifact.stat.isreg | default(false)
        fail_msg: "Không có artifact của phiên bản trước để khôi phục"

    - name: Đảm bảo ứng dụng cũ đang sẵn sàng trước khi thay đổi
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ app_port }}{{ app_ready_path }}"
        method: GET
        status_code: [200]
        timeout: 4
      register: old_readiness
      until: old_readiness.status | default(0) == 200
      retries: 3
      delay: 2

    - name: Kiểm tra artifact nếu thư mục release đã tồn tại
      ansible.builtin.stat:
        path: "{{ release_dir }}/catalog.jar"
        checksum_algorithm: sha256
      register: target_artifact

    - name: Không thay nội dung một phiên bản đã có
      ansible.builtin.assert:
        that:
          - >-
            not (target_artifact.stat.exists | default(false))
            or (
              (target_artifact.stat.isreg | default(false))
              and target_artifact.stat.checksum == local_artifact.stat.checksum
            )
        fail_msg: "Release đã tồn tại với artifact khác; hãy tạo version mới"

    - name: Tạo thư mục phát hành mới
      ansible.builtin.file:
        path: "{{ release_dir }}"
        state: directory
        mode: "0755"

    - name: Chuyển artifact đã build tới thư mục phát hành
      ansible.builtin.copy:
        src: "{{ release_artifact }}"
        dest: "{{ release_dir }}/catalog.jar"
        mode: "0644"

    - name: Chuyển phiên bản và kiểm tra readiness
      when: current_link.stat.lnk_source != release_dir
      block:
        - name: Trỏ symlink current tới bản mới
          ansible.builtin.file:
            src: "{{ release_dir }}"
            dest: "{{ app_root }}/current"
            state: link
            force: true

        - name: Khởi động lại service tại đúng thời điểm chuyển bản
          ansible.builtin.systemd_service:
            name: "{{ app_service }}"
            state: restarted

        - name: Đợi cổng HTTP của ứng dụng mở
          ansible.builtin.wait_for:
            host: 127.0.0.1
            port: "{{ app_port }}"
            state: started
            delay: 1
            timeout: 30

        - name: Kiểm tra readiness của bản mới
          ansible.builtin.uri:
            url: "http://127.0.0.1:{{ app_port }}{{ app_ready_path }}"
            method: GET
            status_code: [200]
            timeout: 4
          register: new_readiness
          until: new_readiness.status | default(0) == 200
          retries: 12
          delay: 5

      rescue:
        - name: Khôi phục symlink về bản trước
          ansible.builtin.file:
            src: "{{ current_link.stat.lnk_source }}"
            dest: "{{ app_root }}/current"
            state: link
            force: true

        - name: Khởi động lại service với bản cũ
          ansible.builtin.systemd_service:
            name: "{{ app_service }}"
            state: restarted

        - name: Xác nhận bản cũ hoạt động trở lại
          ansible.builtin.uri:
            url: "http://127.0.0.1:{{ app_port }}{{ app_ready_path }}"
            method: GET
            status_code: [200]
            timeout: 4
          register: rollback_readiness
          until: rollback_readiness.status | default(0) == 200
          retries: 12
          delay: 5

        - name: Báo lỗi để dừng các batch tiếp theo
          ansible.builtin.fail:
            msg: >-
              Phiên bản {{ app_release }} lỗi trên {{ inventory_hostname }}.
              Đã rollback về {{ current_link.stat.lnk_source }}.
              Dừng rolling deployment để điều tra.

    - name: Kiểm tra lại readiness nếu host đã ở đúng phiên bản
      when: current_link.stat.lnk_source == release_dir
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ app_port }}{{ app_ready_path }}"
        method: GET
        status_code: [200]
        timeout: 4
      register: unchanged_readiness
      until: unchanged_readiness.status | default(0) == 200
      retries: 3
      delay: 2

    - name: Ghi nhận host đã qua kiểm tra
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}: release {{ app_release }}
          đang phục vụ và readiness đạt yêu cầu
```

### Diễn giải thứ tự của playbook

1. **Preflight:** kiểm tra biến phiên bản, cổng và artifact trên controller. Nếu thiếu file hoặc giá trị không hợp lệ, dừng trước khi thay đổi.
2. **Đọc trạng thái cũ:** `stat` với `follow: false` giữ nguyên thông tin symlink `current` và ghi lại `lnk_source`. Chỉ triển khai nếu có đường rollback hợp lệ.
3. **Kiểm tra ứng dụng đang chạy:** nếu bản cũ đã không sẵn sàng, playbook dừng để tránh gây thêm tổn thất năng lực phục vụ.
4. **Stage artifact:** kiểm tra checksum để không thay nội dung một phiên bản đã tồn tại, sau đó tạo thư mục phiên bản mới và copy JAR; chưa đổi đường dẫn mà service đang dùng. Đây là bước chuẩn bị có thể lặp lại.
5. **Chuyển phiên bản:** đổi symlink, khởi động lại service ngay tại task thay đổi, chờ cổng và chờ `/ready` thành công.
6. **Nếu lỗi:** `rescue` trỏ về bản cũ, restart, kiểm tra lại bản cũ và **cố ý gọi `fail`** để dừng các batch còn lại.
7. **Nếu đã cùng phiên bản:** tránh restart không cần thiết nhưng vẫn kiểm tra readiness. Lần chạy lại có thể kiểm tra trạng thái mà không liên tục làm gián đoạn service.

Sơ đồ vòng đời một host:

```mermaid
flowchart TD
    A[Chọn host trong batch] --> B{Preflight và phiên bản cũ hợp lệ?}
    B -- Không --> STOP[Dừng rollout]
    B -- Có --> C[Kiểm tra readiness bản cũ]
    C --> D[Stage artifact mới]
    D --> E{Đã chạy đúng release?}
    E -- Có --> F[Kiểm tra lại readiness]
    E -- Chưa --> G[Đổi symlink và restart]
    G --> H[Đợi cổng và readiness]
    H --> I{Readiness đạt?}
    I -- Có --> J[Host hoàn tất]
    I -- Không --> R[Rollback symlink và restart bản cũ]
    R --> S[Kiểm tra bản cũ]
    S --> STOP
    F --> J
    J --> NEXT{Còn host trong batch kế tiếp?}
    NEXT -- Có --> A
    NEXT -- Không --> DONE[Hoàn tất play]
```

**Giới hạn cố ý của ví dụ:** Playbook chưa tích hợp drain/rejoin tại LB; do đó nó không cam kết không mất yêu cầu khi restart. Nó cũng không tự động tạo unit systemd, user Linux hoặc JAR, không xử lý migration schema và giả định mỗi host có phiên bản trước để rollback. Những giả định này phải được kiểm tra trước khi dùng trong production.

## 7. Bổ sung drain và rejoin load balancer cho production

Nếu backend đang nhận traffic, chỉ dùng `serial: 1` vẫn có thể làm rớt request vào lúc restart. Quy trình triển khai có LB nên có thứ tự:

```text
Chọn host trong batch
    -> chuyển backend sang draining / loại khỏi pool nhận request mới
    -> đợi request đang xử lý hoàn tất (hoặc hết graceful timeout)
    -> triển khai và restart
    -> kiểm tra readiness nội bộ
    -> kiểm tra kết nối từ controller/LB đến backend
    -> đưa backend trở lại pool phục vụ
    -> đợi LB đánh dấu healthy
    -> chuyển sang batch tiếp theo
```

Các thao tác drain/rejoin phụ thuộc sản phẩm LB (HAProxy, NGINX, cloud load balancer, Kubernetes Service, v.v.). Ansible **không có API `/drain` chung áp dụng cho mọi LB**; cần dùng module tương ứng hoặc API quản trị do LB cung cấp.

Một task **minh họa giao diện API giả định**, không thể chạy nguyên xi nếu LB không cung cấp endpoint tương ứng:

```yaml
- name: Yêu cầu LB ngừng điều phối request mới đến backend
  ansible.builtin.uri:
    url: "{{ lb_admin_url }}/backends/{{ inventory_hostname }}/drain"
    method: POST
    headers:
      Authorization: "Bearer {{ lb_api_token }}"
    status_code: [200, 202, 204]
    validate_certs: true
    timeout: 10
  delegate_to: localhost
  become: false
  no_log: true
```

`lb_admin_url` và `lb_api_token` phải do môi trường vận hành cung cấp, token nên lấy từ Ansible Vault hoặc secret manager. Sau lệnh drain, cần thêm bước **poll trạng thái** (ví dụ số kết nối đang hoạt động về 0) theo API LB thực tế. Trạng thái HTTP `202` chỉ có thể nghĩa là yêu cầu đã được nhận, chưa đảm bảo backend ngừng nhận traffic ngay.

Tương tự, task rejoin là API của LB để bật backend trở lại; **chỉ thực hiện sau khi bản triển khai đã vượt kiểm tra readiness thực tế**. Sau rejoin nên chờ LB health check chuyển sang healthy, đồng thời kiểm tra latency/error rate từ hệ thống giám sát.

Trong một play có `serial`, có thể tổ chức:

- `pre_tasks`: drain backend và đợi kết nối cũ hoàn tất.
- `tasks`: stage, switch, restart, readiness; tích hợp `block`/`rescue` khi triển khai thất bại.
- `post_tasks`: rejoin backend và xác nhận healthy khi mọi điều kiện triển khai đã đạt.

Nếu bước triển khai lỗi, không bật lại một backend chưa được xác minh an toàn. Nếu rollback thành công và đã kiểm tra readiness, quy trình có thể hỗ trợ rejoin bản cũ **có điều kiện** theo chính sách của đội. Nếu controller mất kết nối (`UNREACHABLE`) hoặc LB API cũng gặp sự cố, việc tự động phục hồi có thể không diễn ra; cần runbook cô lập host và thao tác thủ công.

## 8. Tại sao phải chủ động dừng rollout khi gặp lỗi?

Từ khóa `serial` mặc định làm thay đổi phạm vi xử lý lỗi theo **batch**; nó không tự bảo đảm mọi lần lỗi đều dừng toàn bộ play. Trong production thường cần chính sách nghiêm ngặt hơn:

```yaml
- name: Rolling deployment thận trọng
  hosts: app_servers
  serial: 1
  any_errors_fatal: true
  tasks:
    - name: Ví dụ điều kiện sức khỏe bắt buộc
      ansible.builtin.assert:
        that:
          - app_port | int > 0
```

Khi một task thất bại, `any_errors_fatal: true` có thể chặn đợt mới sau khi xử lý lỗi trong batch hiện tại. Với batch có nhiều host, Ansible có thể hoàn tất **task gây lỗi** trên các host trong batch trước khi dừng; đừng hiểu là có một lệnh kill đồng bộ ngay tại mili-giây đầu tiên.

### `rescue` có một bẫy quan trọng

Nếu task trong `block` thất bại rồi các task `rescue` đều thành công, Ansible có thể xem lỗi đã được xử lý để tiếp tục play. Lỗi đã rescue **không tự kích hoạt** `any_errors_fatal` hoặc `max_fail_percentage`. Vì mục tiêu của rolling deployment là “bản mới lỗi thì dừng”, ví dụ ở mục 6 đặt:

```yaml
rescue:
  - name: Khôi phục phiên bản cũ
    ansible.builtin.debug:
      msg: "Thực hiện rollback..."
  - name: Chủ động đánh dấu rollout thất bại sau rollback
    ansible.builtin.fail:
      msg: "Phiên bản mới không đạt readiness; không triển khai tiếp"
```

Ví dụ nhỏ này chỉ minh họa điều khiển luồng; rollback thật phải có các task đổi artifact/symlink và xác nhận sức khỏe như playbook đầy đủ.

Với nhu cầu chấp nhận tỷ lệ lỗi khác không, Ansible còn có:

```yaml
serial: 10
max_fail_percentage: 20
```

Ngưỡng được áp dụng trên **batch**, và tỷ lệ lỗi phải **vượt quá** `max_fail_percentage` mới làm dừng. Với batch 10 máy và ngưỡng 20%, hai máy lỗi vẫn chưa vượt ngưỡng; ba máy lỗi thì vượt. Đối với một máy canary hoặc dịch vụ trọng yếu, chấp nhận một số máy lỗi thường không phù hợp.

**Lưu ý giới hạn:** `rescue` không xử lý mọi kiểu lỗi, đặc biệt là lỗi kết nối host bị đánh dấu `UNREACHABLE` hoặc cú pháp playbook không hợp lệ. Nên có monitoring và quy trình khôi phục khi bản mới chưa hoàn tất hoặc LB đang giữ backend ở trạng thái draining.

## 9. Handler và readiness: kiểm tra đúng thời điểm

Ansible thường dùng handler để chỉ restart dịch vụ khi cấu hình thay đổi:

```yaml
tasks:
  - name: Cập nhật cấu hình ứng dụng
    ansible.builtin.template:
      src: catalog.conf.j2
      dest: /etc/catalog/catalog.conf
      mode: "0644"
    notify: Restart catalog

  - name: Chạy ngay handler đang chờ
    ansible.builtin.meta: flush_handlers

  - name: Kiểm tra readiness sau restart
    ansible.builtin.uri:
      url: "http://127.0.0.1:8080/ready"
      status_code: [200]
    register: ready_after_restart
    until: ready_after_restart.status | default(0) == 200
    retries: 12
    delay: 5

handlers:
  - name: Restart catalog
    ansible.builtin.systemd_service:
      name: catalog.service
      state: restarted
```

Nếu không có `meta: flush_handlers`, handler có thể chỉ chạy ở điểm flush tự động, **sau khi** task kiểm tra readiness được thực thi; lúc đó health check có thể kiểm tra bản cũ và cho kết quả đánh lừa. Ví dụ mục 6 gọi `systemd_service` trực tiếp sau khi đổi symlink để kiểm soát chính xác thứ tự.

Đồng thời, nếu có task thất bại sau khi một handler được thông báo mà chưa chạy, host có thể rơi vào trạng thái “cấu hình mới, tiến trình cũ”. Thiết kế rollback cần cân nhắc cả thời điểm handler chạy, tránh phụ thuộc vào handler chưa được flush.

## 10. Cân nhắc tương thích với database và các phiên bản chạy song song

Trong vài phút rolling deployment, **phiên bản cũ và phiên bản mới cùng tồn tại**. Do đó, các phần phụ thuộc phải hỗ trợ giai đoạn chuyển tiếp:

| Thành phần | Câu hỏi cần kiểm tra | Cách giảm rủi ro |
| --- | --- | --- |
| Database | Bản cũ có đọc được schema sau migration không? | Áp dụng **expand → migrate → contract**; chỉ bỏ cột/API cũ sau khi tất cả phiên bản cũ đã rời hệ thống |
| API giữa các service | Bản cũ và mới có tương thích request/response không? | Hỗ trợ song song các trường/API trong giai đoạn chuyển tiếp |
| Session | Restart một node có mất session không? | Shared session store, sticky-session hợp lý, graceful shutdown |
| Job/queue worker | Có thể xử lý lại message mà không tạo side effect không? | Idempotency key, ack/retry và cơ chế drain worker |
| Cache | Bản mới có hiểu dữ liệu cache do bản cũ tạo không? | Versioned keys, TTL hoặc chiến lược cache migration |
| Secret/config | Host cũ còn đọc được cấu hình mới không? | Chuẩn bị biến và secret theo hướng tương thích ngược |

Nếu database migration chỉ được phép chạy một lần, hãy triển khai nó trong một play riêng **trước hoặc sau** batch rollout theo đúng chiến lược tương thích. Với `serial`, `run_once` có thể chạy mỗi batch; không dùng nó như một bảo đảm “toàn chiến dịch chỉ thực hiện một lần”.

## 11. Kiểm tra trước khi chạy production

Từ thư mục chứa `rolling.yml`, artifact và biến nhóm:

```bash
# Xem Ansible và cấu hình đang dùng
ansible --version

# Xác định đúng nhóm máy thuộc inventory
ansible-inventory -i inventories/staging/hosts.yml --graph

# Kiểm tra cú pháp và danh sách host mục tiêu
ansible-playbook -i inventories/staging/hosts.yml rolling.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml rolling.yml --list-hosts

# Xem dự báo thay đổi trong phạm vi staging
ansible-playbook -i inventories/staging/hosts.yml rolling.yml --check --diff

# Thực thi trên staging sau khi đã chuẩn bị đầy đủ artifact/service
ansible-playbook -i inventories/staging/hosts.yml rolling.yml
```

**Đừng suy diễn quá mức từ check mode:** Trong `--check`, các thao tác copy/link/restart có thể chưa thực sự thay đổi. Khi đó readiness check có thể đang đọc **phiên bản cũ**, hoặc một task phụ thuộc file sẽ báo lỗi vì file mới chưa tồn tại thực tế. Vì thế, `--syntax-check` giúp kiểm tra cấu trúc, `--check --diff` giúp xem trước các thay đổi được modules hỗ trợ, nhưng chỉ rollout trên staging mới kiểm chứng trọn vẹn thứ tự và hành vi thực tế.

Trước production, bổ sung các bước:

1. Xác nhận đúng phiên bản artifact, checksum/chữ ký hoặc nguồn build được phê duyệt, và compatibility của runtime.
2. Kiểm tra danh sách host bằng `--list-hosts` và quan hệ inventory. Dùng `--limit` nếu thử canary trong phạm vi nhỏ.
3. Xác nhận đủ capacity khi mất một batch, khả năng drain LB, đường vào kiểm tra readiness và kế hoạch rollback.
4. Lưu thời điểm triển khai, commit/artifact, phiên bản cũ và mới, người chịu trách nhiệm, dashboard error rate/latency.
5. Triển khai production với batch đầu tiên nhỏ; đánh giá lỗi, độ trễ và traffic thực trước khi tăng batch.

Ví dụ lệnh **minh họa** khi có inventory production và playbook đã được tích hợp LB:

```bash
ansible-playbook -i inventories/production/hosts.yml rolling.yml --list-hosts
ansible-playbook -i inventories/production/hosts.yml rolling.yml --syntax-check
ansible-playbook -i inventories/production/hosts.yml rolling.yml --limit app-01
```

Nếu dùng `--limit app-01` thì chỉ host tương ứng chạy playbook; nó không đảm bảo phần LB/capacity đã chuẩn bị đúng. Không nên dùng `--start-at-task` để bỏ qua drain, preflight hoặc health gate bắt buộc chỉ nhằm tiếp tục một rollout thất bại.

## 12. Chẩn đoán các tình huống lỗi phổ biến

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Cả cụm bị restart cùng lúc | Play không có `serial` hoặc play khác vẫn cập nhật tất cả host | Kiểm tra từng play; đặt `serial` đúng play triển khai, xem inventory và chiến lược chạy |
| Tác vụ chuyển batch khi ứng dụng chưa sẵn sàng | Chỉ kiểm tra service/port, không có readiness gate đúng nghĩa | Dùng `uri` + `until` với endpoint readiness; kiểm tra thêm từ LB/controller |
| Cập nhật vẫn gây lỗi người dùng | Backend chưa được drain, request đang xử lý bị cắt, không đủ capacity | Thêm drain và chờ kết nối cũ, graceful shutdown, chọn batch nhỏ hơn |
| Health check báo `200` nhưng người dùng vẫn lỗi | Endpoint chưa kiểm tra dependency thiết yếu hoặc LB chưa phục hồi | Bổ sung readiness đúng nghĩa, smoke test theo đường request thật, theo dõi error rate |
| Một batch lỗi nhưng các batch sau vẫn chạy | Lỗi được `rescue` thành công hoặc chính sách lỗi cho phép tiếp tục | Sau rollback, chủ động `fail`; dùng `any_errors_fatal` khi cần chặn toàn play |
| Rollback không chạy sau khi SSH mất kết nối | Host trở thành `UNREACHABLE`, `rescue` không xử lý loại lỗi này | Isolate host, kiểm tra đường kết nối và dùng runbook khôi phục ngoài luồng |
| Bản mới chưa chạy nhưng health check vẫn pass | Handler restart chưa flush, endpoint đang phục vụ bởi tiến trình cũ | Restart đúng thời điểm hoặc `meta: flush_handlers` trước readiness |
| Migration database chạy lại ở từng batch | Dùng `run_once` trong play có `serial` | Chuyển migration vào play riêng, kiểm tra tính tương thích hai phiên bản |
| `--check` pass nhưng production fail | Check mode không áp dụng đầy đủ thay đổi, readiness kiểm tra bản cũ | Chạy staging thực tế, kiểm tra artifact/permissions và quan sát metrics |
| Đã rollback nhưng LB vẫn giữ backend draining | Không có nhánh phục hồi LB, API thất bại hoặc controller mất kết nối | Xác nhận readiness bản cũ, kiểm tra trạng thái LB và áp dụng quy trình rejoin có kiểm soát |

### Phân tích theo tín hiệu

Khi deployment thất bại, thu thập theo trình tự: **host/batch nào đang xử lý → phiên bản đang được symlink trỏ đến → trạng thái service → log ứng dụng → readiness nội bộ → trạng thái backend trên LB → metrics bên ngoài**. Đọc lại `ansible-playbook` recap để xem `failed` và `unreachable`, nhưng đừng chỉ căn cứ vào `rescued` để kết luận deployment đã thành công.

Nếu service vẫn bị lỗi sau rollback, không tự mở lại backend để “khôi phục lưu lượng”. Cần giữ host ngoài pool, xác minh phiên bản cũ, điều tra quyền, artifact, DB/schema và đường mạng trước khi tiếp tục.

## 13. Bài tập thực hành

**Bài tập 1 — Dự đoán các batch.** Với 8 host trong nhóm `app_servers`, hãy dự đoán trình tự batch của `serial: 1`, `serial: 2`, `serial: "25%"` và `serial: [1, 2, "100%"]`. Giải thích vì sao `serial` không tương đương `forks`.

**Bài tập 2 — Thử readiness chậm.** Trên staging, thiết lập service để `/ready` trả `503` trong 15 giây đầu sau restart rồi trả `200`. Chạy `rolling.yml` và quan sát `until`/`retries`/`delay`. Đảm bảo Ansible chỉ qua đợt tiếp theo khi endpoint sẵn sàng.

**Bài tập 3 — Cố ý làm phiên bản mới lỗi.** Dùng artifact giả lập không sẵn sàng ở `/ready`, còn phiên bản trước chạy tốt. Xác nhận `rescue` trỏ symlink về bản trước, restart, kiểm tra lại rồi gọi `fail` để không chuyển sang batch kế tiếp.

**Bài tập 4 — Tích hợp với LB thực tế.** Tại môi trường lab, sử dụng API/module hợp lệ của LB để drain một backend, chờ connections đang xử lý kết thúc, cập nhật ứng dụng, kiểm tra readiness từ controller và rejoin backend. Theo dõi backend ở từng trạng thái.

**Bài tập 5 — Đánh giá capacity.** Cụm có sáu host, mỗi host chịu an toàn 200 request/giây và tải đỉnh 850 request/giây. Nếu cần dự phòng thêm một host sự cố độc lập, so sánh `serial: 1` với `serial: 2` theo công thức ở mục 3 và chọn phương án có dư địa phù hợp.

### Câu hỏi tự đánh giá

1. Tại sao `serial: 1` chưa đủ đảm bảo zero downtime khi ứng dụng ở sau load balancer?
2. Nếu HTTP port đã mở nhưng `/ready` trả `503`, Ansible nên chuyển sang máy tiếp theo chưa? Vì sao?
3. Vì sao `rescue` thành công đôi khi cần có thêm một task `fail` trong rolling deployment?
4. Sự khác nhau giữa readiness kiểm tra tại `127.0.0.1` và readiness kiểm tra từ LB/controller là gì?
5. Tại sao `run_once` trong play có `serial` không phù hợp cho migration chỉ thực hiện một lần?
6. Hạn chế quan trọng của `--check --diff` khi kiểm tra playbook có restart service và health check là gì?

## 14. Nguyên tắc vận hành cần nhớ

Rolling deployment đáng tin cậy cần một chuỗi kiểm soát rõ ràng: **chọn số host an toàn → drain traffic → triển khai một batch → restart đúng thời điểm → xác nhận readiness → rejoin và quan sát → mới cập nhật batch tiếp theo**. Ansible `serial` cung cấp cơ chế chia batch; `uri`, `wait_for` và điều kiện `until` cung cấp điểm kiểm tra; `block`/`rescue` hỗ trợ phục hồi và `any_errors_fatal` giúp ngăn rollout tiếp tục khi có lỗi. Các điều kiện bảo vệ hạ tầng như capacity, schema tương thích, artifact kiểm chứng và API load balancer phải được thiết kế ngoài playbook lõi.

### Tài liệu tham khảo chính thức

- [Ansible: Controlling playbook execution — `serial`, `throttle` và chiến lược chạy](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible: Continuous Delivery and Rolling Upgrades — ví dụ kết hợp LB](https://docs.ansible.com/projects/ansible/latest/playbook_guide/guide_rolling_upgrade.html)
- [Ansible: `ansible.builtin.uri` — kiểm tra HTTP và response status](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/uri_module.html)
- [Ansible: `ansible.builtin.wait_for` — chờ cổng/kết nối](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_module.html)
- [Ansible: Error handling — `any_errors_fatal` và `max_fail_percentage`](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible: Blocks — xử lý lỗi với `rescue` và `always`](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html)
- [Ansible: Handlers — thời điểm chạy và `flush_handlers`](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible: `ansible.builtin.stat` — kiểm tra symlink và `lnk_source`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
