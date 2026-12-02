# Lấy artifact đã được phát hành và kiểm tra checksum bằng Ansible

## 1. Vì sao phải tải đúng artifact rồi xác minh?

Trong triển khai ứng dụng, **artifact** là sản phẩm đã được tạo ra từ quy trình build và phát hành: tệp `.jar`, `.war`, `.zip`, `.tar.gz`, gói cài đặt hoặc một binary thực thi. Artifact cần được kiểm thử, gắn phiên bản và lưu tại một kho phân phối trước khi triển khai. Khi quản lý nhiều máy bằng Ansible, cách làm nhất quán là lấy **cùng một bản phát hành đã xác định** thay vì build lại ứng dụng trên từng máy đích.

Ví dụ một pipeline CI phát hành `demo-api-1.8.3.jar`. Nhóm vận hành muốn triển khai chính xác tệp đó lên nhóm `appservers`. Chỉ biết URL tải xuống chưa đủ: nội dung ở URL có thể bị thay thế, hỏng trong quá trình lưu trữ hoặc thay đổi do thao tác phát hành. Cần kiểm tra **checksum** trước khi đưa tệp vào đường dẫn đang phục vụ ứng dụng.

**Checksum SHA-256** là giá trị băm đại diện cho nội dung tệp. Hai tệp có byte khác nhau sẽ có khả năng cực kỳ cao cho ra checksum khác nhau. Khi so sánh giá trị SHA-256 của artifact tải về với giá trị mong đợi đã được xác minh từ quy trình phát hành, ta kiểm tra được tính toàn vẹn của dữ liệu.

Sau bài này, bạn có thể:

- Phân biệt artifact, version, URL phát hành, checksum và nguồn cung cấp checksum đáng tin cậy.
- Viết playbook dùng `ansible.builtin.get_url` để tải artifact có ràng buộc SHA-256.
- Kiểm tra lại tệp trên máy đích bằng `ansible.builtin.stat` và `ansible.builtin.assert`.
- Biết khi nào nên tải trực tiếp trên managed node, khi nào nên tải một lần ở control node.
- Tổ chức file theo phiên bản, giảm tải xuống lặp lại và chặn việc kích hoạt bản phát hành sai.
- Nhận diện giới hạn của `--check`, lỗi chứng chỉ TLS, sai checksum và các nguy cơ về quyền truy cập artifact.

Đây là một bài trong chương **Triển khai ứng dụng**, thuộc lộ trình quản lý cấu hình hạ tầng với Ansible: inventory xác định máy đích, playbook mô tả trạng thái mong muốn, module thực hiện thay đổi, biến Jinja2 cung cấp thông tin bản phát hành, còn Vault có thể bảo vệ credential để truy cập kho artifact.

## 2. Mô hình phát hành và kiểm tra toàn vẹn

```mermaid
flowchart TD
    A[CI build và kiểm thử] --> B[Phát hành artifact có version]
    A --> C[Tạo SHA-256 từ artifact đã phát hành]
    B --> D[Kho artifact: repository hoặc release registry]
    C --> E[Manifest hoặc bản ghi release được phê duyệt]
    D --> F[Ansible tải artifact]
    E --> F
    F --> G{Checksum thực tế khớp checksum kỳ vọng?}
    G -- Không --> H[Dừng playbook, không kích hoạt release]
    G -- Có --> I[Lưu bản release bất biến theo version]
    I --> J[Kiểm thử và kích hoạt phiên bản mới]
```

| Thành phần | Ví dụ minh họa | Ý nghĩa |
|---|---|---|
| Artifact | `demo-api-1.8.3.jar` | Tệp chứa chương trình đã build |
| Version | `1.8.3` | Chỉ rõ bản cần triển khai |
| Release URL | `https://artifacts.example.test/releases/demo-api/1.8.3/demo-api-1.8.3.jar` | Địa chỉ phân phối artifact đã phát hành |
| Checksum kỳ vọng | Chuỗi hex SHA-256 gồm 64 ký tự | Giá trị chuẩn từ release đã được xác minh |
| Checksum thực tế | SHA-256 của tệp trên managed node | Giá trị được tính trên nội dung đã nhận |
| Đường dẫn release | `/opt/demo-api/releases/demo-api-1.8.3.jar` | Lưu bản ứng dụng theo phiên bản để có thể truy vết |

**Phân biệt tính toàn vẹn và tính xác thực:** checksum chỉ có tác dụng khi **giá trị kỳ vọng** được lấy từ nguồn tin cậy. Nếu kẻ tấn công thay được cả artifact lẫn checksum trên cùng một trang, việc so sánh vẫn có thể khớp. Trong hệ thống quan trọng, nên lấy checksum từ release manifest được ký hoặc bản ghi pipeline đã phê duyệt, kiểm soát quyền xuất bản artifact và cân nhắc xác minh chữ ký số/attestation. SHA-256 không tự thay thế cơ chế xác minh người phát hành.

## 3. Điều kiện trước khi viết playbook

Giả sử có một kho artifact HTTPS mà **managed node truy cập được** và một inventory chứa nhóm `appservers` là máy Linux. Trên control node đã cài Ansible; Ansible có thể kết nối managed node và sử dụng `become` để ghi vào `/var/cache` hoặc `/opt`.

Yêu cầu về bản phát hành:

1. Artifact đã build xong và đã được phát hành; **không build lại** trên managed node.
2. Có tên và version rõ ràng; URL/version không tự động trỏ sang bản `latest` đang thay đổi.
3. Có SHA-256 kỳ vọng gắn đúng **cùng một tệp** trong manifest hoặc hệ thống phát hành đáng tin cậy.
4. Dịch vụ đích, kiến trúc CPU và runtime (ví dụ Java) tương thích với artifact.
5. Managed node có kết nối mạng tới kho artifact và có khả năng xác thực TLS; nếu kho riêng tư, có credential truy cập phù hợp.

Để lấy SHA-256 từ hệ thống **xuất bản** artifact, người phát hành có thể chạy:

```bash
sha256sum dist/demo-api-1.8.3.jar
```

Kết quả thông thường gồm chuỗi 64 ký tự hex, khoảng trắng và tên tệp. Giá trị này phải được lưu trong release manifest, được đối chiếu với artifact thực sự được đưa lên kho và được phê duyệt trước khi playbook dùng. Đừng lấy checksum bằng cách tính lại trên tệp vừa tải rồi coi đó là giá trị kỳ vọng: làm vậy chỉ chứng minh tệp khớp với chính nó.

**Tên miền `artifacts.example.test`, `demo-api` và version trong bài đều là minh họa**. Chúng phải được thay bằng URL, phiên bản và checksum có thật của môi trường thực hành; không có artifact tương ứng để tải từ tên miền ví dụ.

## 4. Khóa thông tin bản phát hành trong tệp biến

Tách thông tin phát hành khỏi logic triển khai giúp nhóm vận hành review một thay đổi release mà không phải sửa playbook.

```yaml
# release-lock.yml
---
artifact_name: demo-api
artifact_version: '1.8.3'
artifact_sha256: 'REPLACE_WITH_VERIFIED_64_HEX_SHA256'
```

`artifact_sha256` **cố ý để placeholder không hợp lệ**. Trước khi chạy, thay bằng 64 ký tự hex SHA-256 được chứng thực cho đúng artifact; playbook bên dưới có bước kiểm tra để ngăn người dùng quên thay. Một nguồn release đáng tin cậy cũng có thể cung cấp cả URL và checksum trong manifest có kiểm soát truy cập.

Ví dụ cấu trúc dự án:

```text
ansible-deploy/
├── inventory/
│   └── production.yml
├── release-lock.yml
└── deploy-artifact.yml
```

Inventory mẫu (địa chỉ IP thuộc dải dành cho tài liệu):

```yaml
# inventory/production.yml
---
all:
  children:
    appservers:
      hosts:
        app01.example.test:
          ansible_host: 192.0.2.10
        app02.example.test:
          ansible_host: 192.0.2.11
```

Với môi trường khác, có thể giữ cùng playbook và tạo tệp release-lock riêng theo quy trình phát hành. Điều quan trọng là phiên bản và checksum được chọn đồng bộ, không kết hợp URL của bản mới với digest bản cũ.

## 5. Playbook: tải và xác minh SHA-256 trên managed node

Ví dụ chính sử dụng module thuộc `ansible.builtin`, không cần collection bên ngoài. `get_url` chạy tải xuống **trên mỗi managed node**, không phải tự động tải lên control node rồi phân phối. Các máy phải truy cập được URL.

```yaml
# deploy-artifact.yml
---
- name: Lay artifact da phat hanh va xac minh SHA-256
  hosts: appservers
  become: true
  vars_files:
    - release-lock.yml
  vars:
    artifact_base_url: 'https://artifacts.example.test/releases/demo-api'
    artifact_filename: '{{ artifact_name }}-{{ artifact_version }}.jar'
    artifact_url: '{{ artifact_base_url }}/{{ artifact_version }}/{{ artifact_filename }}'
    artifact_cache_dir: /var/cache/demo-api
    artifact_release_dir: /opt/demo-api/releases
    artifact_download_path: '{{ artifact_cache_dir }}/{{ artifact_filename }}'
    artifact_release_path: '{{ artifact_release_dir }}/{{ artifact_filename }}'

  tasks:
    - name: Kiem tra release version va checksum duoc truyen vao
      ansible.builtin.assert:
        that:
          - artifact_version is match('^[A-Za-z0-9][A-Za-z0-9._-]*$')
          - artifact_sha256 is match('^[0-9A-Fa-f]{64}$')
        fail_msg: 'Version hoac SHA-256 khong hop le; kiem tra release-lock.yml'

    - name: Tao thu muc cache artifact
      ansible.builtin.file:
        path: '{{ artifact_cache_dir }}'
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Tai artifact va kiem tra SHA-256 trong luc tai
      ansible.builtin.get_url:
        url: '{{ artifact_url }}'
        dest: '{{ artifact_download_path }}'
        checksum: 'sha256:{{ artifact_sha256 }}'
        owner: root
        group: root
        mode: '0644'
        validate_certs: true
        force: false
        timeout: 60

    - name: Tinh lai SHA-256 cua tep vua tai
      ansible.builtin.stat:
        path: '{{ artifact_download_path }}'
        checksum_algorithm: sha256
        get_checksum: true
      register: artifact_stat

    - name: Chan thao tac tiep theo neu noi dung khong khop
      ansible.builtin.assert:
        that:
          - artifact_stat.stat.exists
          - artifact_stat.stat.isreg
          - (artifact_stat.stat.checksum | lower) == (artifact_sha256 | lower)
        fail_msg: 'Artifact khong ton tai hoac SHA-256 khong khop release duoc phe duyet'

    - name: Tao thu muc chua cac ban release
      ansible.builtin.file:
        path: '{{ artifact_release_dir }}'
        state: directory
        owner: root
        group: root
        mode: '0755'

    - name: Sao chep artifact da xac minh vao duong dan release
      ansible.builtin.copy:
        src: '{{ artifact_download_path }}'
        dest: '{{ artifact_release_path }}'
        remote_src: true
        owner: root
        group: root
        mode: '0644'

    - name: Xac minh SHA-256 cua ban sao duoc luu trong release
      ansible.builtin.stat:
        path: '{{ artifact_release_path }}'
        checksum_algorithm: sha256
      register: release_stat

    - name: Bao dam ban release cuoi cung khop checksum
      ansible.builtin.assert:
        that:
          - release_stat.stat.exists
          - release_stat.stat.isreg
          - (release_stat.stat.checksum | lower) == (artifact_sha256 | lower)
        fail_msg: 'Ban sao trong thu muc release khong khop SHA-256'
```

Điểm cần chú ý khi đọc playbook:

- `checksum: 'sha256:{{ artifact_sha256 }}'` buộc `get_url` kiểm tra nội dung theo digest đã chọn. Nếu nội dung tải về không khớp, task thất bại và các task phía sau mặc định không được chạy trên host lỗi.
- Nếu tệp đích tồn tại và có checksum trùng giá trị mong đợi, `get_url` có thể bỏ qua tải xuống khi `force: false`; điều này giảm tải mạng và hỗ trợ chạy lặp lại.
- `stat` tính SHA-256 trên chính managed node. `assert` kiểm tra lại giá trị trên tệp đã tải và bản sao trong thư mục release. Hai bước xác minh sau chỉ tăng khả năng quan sát và xác thực đường dẫn cuối, **không thay thế digest đáng tin cậy đầu vào**.
- `copy` với `remote_src: true` đọc tệp nguồn **trên managed node**, phù hợp vì `get_url` trước đó cũng tải trên host này. Nếu tệp nguồn nằm ở control node, cách dùng `copy` phải khác (xem mục 7).
- `mode: '0644'` phù hợp với artifact không chứa bí mật và cần được đọc bởi dịch vụ. Nếu artifact nhạy cảm, phải thiết kế nhóm sở hữu/quyền truy cập thích hợp, không mặc định dùng quyền này.
- Playbook dừng sau bước đặt artifact vào thư mục release. **Việc kích hoạt dịch vụ được tách ra** để chỉ xảy ra sau kiểm tra nội dung và quy trình chấp thuận triển khai.

### Tại sao lại kiểm tra checksum thêm lần nữa bằng `stat`?

`get_url` đã hỗ trợ kiểm tra checksum lúc tải, nên `stat` không phải bước bắt buộc cho mọi hệ thống. Tuy nhiên, nó hữu ích để xác nhận tệp đã có ở đường dẫn dự kiến, tạo điểm kiểm tra rõ ràng và xác minh bản sao sau khi chuyển vào thư mục release. `stat` mặc định có thể sử dụng thuật toán khác; hãy chỉ định `checksum_algorithm: sha256` để so sánh cùng loại với checksum kỳ vọng.

## 6. Hiểu hai cách khai báo checksum trong `get_url`

Module `ansible.builtin.get_url` nhận cú pháp `checksum: 'algorithm:checksum'` hoặc `checksum: 'algorithm:URL'`.

**Cách 1 — Dùng digest cố định đã duyệt:**

```yaml
- name: Tai ban release da duoc khoa checksum
  ansible.builtin.get_url:
    url: '{{ artifact_url }}'
    dest: '{{ artifact_download_path }}'
    checksum: 'sha256:{{ artifact_sha256 }}'
```

Đây là lựa chọn phù hợp khi playbook hoặc release-lock giữ digest cố định và quy trình review kiểm tra mỗi lần nâng version.

**Cách 2 — Dùng URL cung cấp checksum:**

```yaml
- name: Tai artifact voi checksum duoc cong bo tai URL
  ansible.builtin.get_url:
    url: 'https://artifacts.example.test/releases/demo-api/1.8.3/demo-api-1.8.3.jar'
    dest: /var/cache/demo-api/demo-api-1.8.3.jar
    checksum: 'sha256:https://artifacts.example.test/releases/demo-api/1.8.3/sha256sum.txt'
```

Ở cách 2, Ansible tải nội dung checksum từ URL được khai báo để xác minh artifact. Cần bảo đảm **định dạng tệp checksum phù hợp** với module và checksum đó thuộc đúng artifact; không phải mọi API trả checksum dưới dạng JSON đều dùng trực tiếp ở đây được. Nếu checksum URL và artifact cùng bị thao túng, phép so sánh vẫn có thể thành công. Với triển khai sản xuất cần kiểm soát chặt, nên ưu tiên digest được khóa trong manifest/commit đã xác minh hoặc đi kèm chữ ký, thay vì tin một checksum động tại URL.

Không dùng MD5 hoặc SHA-1 như lựa chọn mặc định cho quy trình xác minh artifact mới khi hệ thống hỗ trợ SHA-256. Các thuật toán băm phải được managed node hỗ trợ; trên hệ thống có chính sách FIPS, một số thuật toán cũ có thể không khả dụng.

## 7. Nếu managed node không truy cập được kho artifact

Một số hạ tầng không cho máy production kết nối trực tiếp tới registry. Khi đó, **control node hoặc một runner triển khai được cấp quyền** có thể tải và xác minh artifact một lần, sau đó phân phối qua kết nối Ansible tới các máy.

| Mô hình | Tải thực tế diễn ra ở đâu? | Cách chuyển tới managed node |
|---|---|---|
| `get_url` thông thường trong play | Mỗi managed node | Không cần chuyển thêm nếu tệp đã ở host đích |
| `get_url` với `delegate_to: localhost` và `run_once` | Control node | `ansible.builtin.copy` với `src` là file local trên controller |
| Artifact có sẵn trong runner/CI | Control node hoặc execution environment | `ansible.builtin.copy` hoặc cơ chế phân phối nội bộ được kiểm soát |

Ví dụ phần task được dùng **thay cho bước tải trực tiếp** khi control node có mạng và đã có thư mục `/var/tmp/ansible-artifacts` an toàn:

```yaml
- name: Tai artifact mot lan tren control node
  ansible.builtin.get_url:
    url: '{{ artifact_url }}'
    dest: '/var/tmp/ansible-artifacts/{{ artifact_filename }}'
    checksum: 'sha256:{{ artifact_sha256 }}'
    mode: '0600'
    validate_certs: true
  become: false
  delegate_to: localhost
  run_once: true

- name: Phan phoi artifact da xac minh tu control node
  ansible.builtin.copy:
    src: '/var/tmp/ansible-artifacts/{{ artifact_filename }}'
    dest: '{{ artifact_download_path }}'
    owner: root
    group: root
    mode: '0644'
```

Thư mục cache trên managed nodes vẫn phải được tạo trước bước `copy`; thư mục cache trên control node cần được tạo trước bằng quyền hạn chế phù hợp. Sau khi phân phối, **giữ các bước `stat`/`assert` trên managed node** từ mục 5 để kiểm tra SHA-256 ở điểm đến. Trong mô hình này, `copy` **không** đặt `remote_src: true` vì nguồn nằm trên control node.

Nếu chạy Ansible qua Automation Controller hoặc containerized execution environment, `localhost` của job là **môi trường runtime của job**, không nhất thiết là laptop của người vận hành hay filesystem bền vững giữa các job. Hãy thiết kế nơi cache và cách phân phối phù hợp với vòng đời execution environment; không giả định một tệp tải tại `/var/tmp` trong job trước sẽ tồn tại ở job sau.

## 8. Tải artifact riêng tư và xử lý credential

Kho artifact doanh nghiệp thường cần token, Basic Auth, mTLS hoặc credential ngắn hạn. **Không gắn mật khẩu/token vào URL được commit trong playbook** và không in ra kết quả của task nếu nó có thể chứa thông tin nhạy cảm. Credential có thể được cấp qua Ansible Vault, CI secret store, hoặc credential của nền tảng điều khiển.

Ví dụ repository chấp nhận HTTP Basic Authentication, các biến bí mật `artifact_repo_user` và `artifact_repo_password` được cấp từ kho bí mật phù hợp:

```yaml
- name: Tai artifact tu registry rieng tu
  ansible.builtin.get_url:
    url: '{{ artifact_url }}'
    dest: '{{ artifact_download_path }}'
    checksum: 'sha256:{{ artifact_sha256 }}'
    url_username: '{{ artifact_repo_user }}'
    url_password: '{{ artifact_repo_password }}'
    force_basic_auth: true
    validate_certs: true
    mode: '0600'
  no_log: true
```

`force_basic_auth: true` chỉ nên dùng khi registry yêu cầu và cách xác thực đã được kiểm chứng, đặc biệt phải đảm bảo HTTPS và địa chỉ máy chủ đúng. Nếu registry hỗ trợ Bearer token hoặc HTTP header riêng, có thể dùng tham số `headers` theo tài liệu của module, nhưng cần xem xét cách header được xử lý khi có redirect. Không gắn token vào query string và không vô hiệu hóa xác minh chứng chỉ bằng `validate_certs: false` để sửa tạm lỗi TLS.

`no_log: true` giúp hạn chế lộ thông tin task, nhưng không xóa thông tin nhạy cảm đã tồn tại trong artifact và không bảo đảm mọi log của proxy/registry/ứng dụng đều an toàn. Credential Vault dùng để giải mã biến là một cơ chế độc lập với credential để kết nối managed node và credential để tải artifact.

## 9. Từ artifact đã xác minh đến bản release đang chạy

Sau bước xác minh, các phiên bản nên nằm ở đường dẫn riêng:

```text
/opt/demo-api/
├── releases/
│   ├── demo-api-1.8.2.jar
│   └── demo-api-1.8.3.jar
└── current.jar -> releases/demo-api-1.8.3.jar
```

Một cách chuyển phiên bản là tạo symbolic link `current.jar` trỏ tới release đã được kiểm chứng. Thao tác này giả định service `demo-api` và unit systemd đã được cấu hình để khởi chạy đường dẫn `/opt/demo-api/current.jar`.

```yaml
# Cac task minh hoa cho giai doan promote, chay SAU buoc xac minh.
- name: Kich hoat artifact da duoc xac minh
  ansible.builtin.file:
    src: '{{ artifact_release_path }}'
    dest: /opt/demo-api/current.jar
    state: link
    force: true
  notify: Restart demo-api

# Trong handlers/main.yml cua role hoac muc handlers cua play.
- name: Restart demo-api
  ansible.builtin.systemd_service:
    name: demo-api
    state: restarted
```

Hai đoạn YAML trên minh họa **task và handler ở các vị trí khác nhau**; khi viết playbook thực tế, handler phải nằm dưới `handlers:` của play hoặc trong `handlers/main.yml` của role, không đặt cùng cấp lẫn với task trong một danh sách. Chỉ thực hiện bước promote khi việc kiểm tra checksum, quyền đọc của service, điều kiện runtime và kiểm thử cần thiết đã hoàn tất.

Lựa chọn triển khai này có ưu điểm: mỗi bản release giữ đường dẫn riêng, dễ xác định bản đang chạy, dễ quay lại bản cũ. Tuy nhiên, **chuyển symlink không tự bảo đảm ứng dụng chạy thành công**. Cần chạy health check sau restart, quan sát log và có phương án rollback đã được thử trước. Khi cấu hình nhiều máy, có thể dùng `serial` trong play để rollout theo từng nhóm nhỏ và hạn chế ảnh hưởng nếu một máy lỗi.

Với artifact `.tar.gz` hoặc `.zip`, quy trình hợp lý là **tải trước bằng `get_url` có checksum**, sau đó dùng `ansible.builtin.unarchive` với `remote_src: true` trên managed node. Module `unarchive` không nên được dùng thay cho bước xác minh tải xuống. Cần đánh giá an toàn đường dẫn bên trong archive trước khi giải nén và triển khai vào thư mục riêng theo version.

## 10. Check mode, diff mode và tính idempotent

Chạy thử Ansible trước khi thay đổi hạ tầng là thói quen tốt, nhưng cần phân biệt **dự báo** với **xác minh checksum thật**.

```bash
# Kiem tra cu phap playbook.
ansible-playbook -i inventory/production.yml deploy-artifact.yml --syntax-check

# Du bao thay doi, doc ky canh bao cua cac task tai file.
ansible-playbook -i inventory/production.yml deploy-artifact.yml --check

# Chay tren moi truong da duoc phe duyet.
ansible-playbook -i inventory/production.yml deploy-artifact.yml

# Chay lai sau thanh cong de kiem tra tinh lap lai.
ansible-playbook -i inventory/production.yml deploy-artifact.yml
```

`ansible.builtin.get_url` hỗ trợ **check mode một phần**: trong check mode nó thường đưa ra HTTP HEAD request và có thể dự báo `changed` không chính xác so với lần tải thực. Do không tải toàn bộ artifact, checksum thật có thể chưa được kiểm chứng; các task `stat`/`assert` phụ thuộc vào tệp chưa tồn tại cũng có thể thất bại trong lượt chạy thử đầu tiên. Bởi vậy, **không coi kết quả `--check` là bằng chứng artifact đã được tải và xác minh**. Có thể thiết kế nhánh riêng cho bước dự báo (bỏ qua task cần nội dung thật khi `ansible_check_mode`) nhưng vẫn phải có lượt chạy thực hoặc kiểm thử chuyên biệt trước khi promote.

`--diff` cũng không thay thế việc tính checksum. Đối với artifact nhị phân, nội dung diff thường không có ý nghĩa như diff tệp cấu hình và có thể gây nhiễu; đối với bước dùng token, cần hạn chế log và diff để tránh lộ dữ liệu. Chạy lại playbook sau khi tải thành công thường không tải lại artifact nếu checksum đã trùng và `force: false`, đồng thời các bước `copy`, `file` không thay đổi nếu trạng thái đã đúng.

Lưu ý: `get_url` tự kiểm tra checksum ở **đường dẫn `dest` của task tải**. Nếu một bản release đã copy trước đó bị sửa độc lập trong `/opt/demo-api/releases/`, checksum cache vẫn đúng; bởi vậy bước `stat` sau khi copy là một kiểm tra hữu ích ở đường dẫn cuối.

## 11. Tình huống lỗi và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hành động nên làm |
|---|---|---|
| `get_url` trả `404 Not Found` | Version, artifact filename hoặc path không tồn tại trong registry | Kiểm tra release manifest và URL đầy đủ; không tự thay sang `latest` |
| `401 Unauthorized` / `403 Forbidden` | Thiếu token, sai quyền truy cập repository | Kiểm tra credential, quyền runner/host, tránh in token ra log |
| Lỗi chứng chỉ HTTPS | CA chưa tin cậy, tên miền sai, chứng chỉ quá hạn | Sửa trust chain/TLS và endpoint; không tắt `validate_certs` |
| Checksum không khớp | Artifact sai version, tệp bị thay thế/hỏng, checksum lấy nhầm | Dừng promote; đối chiếu digest với nguồn phát hành đã xác minh |
| `stat` trả checksum undefined | Tệp không tồn tại, không phải regular file hoặc không đọc được | Kiểm tra task tải, quyền đường dẫn và kết quả của `stat` |
| Có file trong cache nhưng bản release sai | Lỗi sao chép hoặc đường dẫn release bị thay đổi ngoài Ansible | So sánh SHA-256 ở cả hai đường dẫn, không kích hoạt bản sai |
| Chạy được local nhưng không chạy trên production | Managed node không có mạng, proxy/CA khác, credential thiếu | Cân nhắc tải một lần trên controller và phân phối qua `copy` |
| `--check` báo changed dù file có thể đã đúng | `get_url` chỉ mô phỏng một phần | Dùng lượt chạy thực hoặc bước kiểm tra digest riêng; không kết luận từ check mode |
| Nhiều máy dùng artifact khác nhau | Dùng URL động hoặc version/checksum không được khóa | Dùng release manifest bất biến và cùng cặp version–SHA-256 |
| Tệp tải xong nhưng service không khởi động | Sai runtime, cấu hình app, quyền, hoặc lỗi bản phát hành | Health check, đọc log dịch vụ, quay lại bản đã kiểm chứng |

Khi gặp lỗi checksum, **không được sửa giá trị kỳ vọng cho khớp với tệp vừa tải mà chưa xác minh nguồn**. Hành động đó làm mất ý nghĩa của kiểm tra toàn vẹn. Hãy kiểm tra hệ thống phát hành và chữ ký hoặc bản ghi phê duyệt trước khi quyết định artifact nào mới là bản đúng.

## 12. Các phương án nâng cao cho môi trường nhiều máy

**Kho artifact nội bộ/mirror:** Khi máy production bị hạn chế Internet, phát hành artifact vào kho nội bộ có quyền truy cập kiểm soát; vẫn giữ nguyên cặp version–checksum. Đồng bộ một tệp sang kho mới không nên làm thay đổi nội dung byte và SHA-256.

**Quản lý release manifest:** Xem `release-lock.yml` là thông tin đầu vào cần review, gắn với build pipeline, approval và lịch sử rollback. Trong CI/CD có thể tạo manifest tự động sau bước build, nhưng cần bảo đảm manifest đi cùng đúng artifact được xuất bản và không bị sửa sau khi duyệt.

**Rollout theo nhóm:** Nếu playbook thực hiện cả tải, kiểm tra và kích hoạt ứng dụng, chia inventory bằng `serial` để triển khai lần lượt. Kiểm tra health ở mỗi nhóm trước khi tiếp tục; khi một host lỗi checksum, không để nhóm tiếp theo nhận artifact chưa xác minh.

**Đường truyền và proxy:** `get_url` chạy trên managed node mặc định nên DNS, proxy, firewall và trust store của host đích ảnh hưởng trực tiếp. Khi dùng `delegate_to`, những điều kiện này chuyển sang máy được ủy quyền. Cần ghi rõ nơi tệp được tải và đường dẫn đích để tránh nhầm lẫn.

**Artifact rất lớn:** Kiểm tra dung lượng ổ đĩa, kích thước cache và release directory, giới hạn timeout, chính sách dọn bản cũ và dung lượng mạng trước khi rollout hàng loạt. Chỉ dọn cache/bản cũ theo quy trình giữ lại bản rollback; không xóa tự động phiên bản đang được sử dụng.

**An toàn chuỗi cung ứng:** Với yêu cầu bảo mật cao, kết hợp checksum với xác minh chữ ký số, attestation về build, SBOM và chính sách người được phép phát hành. Ansible đảm nhận khâu triển khai nhất quán, còn độ tin cậy của artifact bắt đầu từ pipeline và registry.

## 13. Bài tập tự kiểm tra

### Bài tập A — Bản phát hành sai checksum

Một release manifest đã phê duyệt ghi SHA-256 của `demo-api-1.8.3.jar`. Khi tải về, `get_url` báo checksum khác. Người vận hành đề xuất cập nhật ngay `release-lock.yml` bằng checksum trên tệp tải được để playbook tiếp tục. Có nên làm vậy?

**Gợi ý:** Không. Dừng triển khai và điều tra release pipeline, registry, version, URL và digest chính thức. Giá trị kỳ vọng phải có nguồn tin cậy, không được lấy từ tệp chưa được xác minh.

### Bài tập B — Máy đích không được phép ra Internet

Nhóm `appservers` không truy cập được registry, nhưng control node có thể. Bạn sẽ chuyển cách tải ra sao?

**Gợi ý:** Tải và kiểm tra một lần trên control node qua `delegate_to: localhost`, `run_once: true`, dùng `ansible.builtin.copy` từ local sang host đích và `stat`/`assert` kiểm tra SHA-256 sau khi phân phối. Cấp quyền hạn chế cho cache trên controller.

### Bài tập C — Check mode thành công có đủ chưa?

Một playbook sử dụng `get_url` đã chạy `--check` và in `ok`. Có được khẳng định đã tải được đúng artifact và có thể kích hoạt production ngay không?

**Gợi ý:** Chưa. `get_url` chỉ hỗ trợ check mode một phần; nó không nhất thiết tải và băm toàn bộ nội dung. Cần thực sự kiểm tra tệp trước promote, cùng các bước kiểm thử runtime/health phù hợp.

### Bài tập D — Nhiều máy và một release

Hai máy ứng dụng tải từ URL `/latest/app.jar`, nhưng sau khi máy thứ nhất hoàn tất, pipeline phát hành bản mới. Rủi ro gì xảy ra và cách khắc phục?

**Gợi ý:** Hai máy có thể nhận hai artifact khác nhau trong cùng lượt triển khai. Khóa version, đường dẫn và SHA-256 từ manifest đã phê duyệt rồi dùng cùng thông tin đó trên tất cả các host.

### Bài tập E — Nhận biết thư viện và nguồn tệp

Trong mô hình tải artifact trên managed node, vì sao `copy` dùng `remote_src: true`, nhưng khi tải artifact trên controller rồi phân phối thì không?

**Gợi ý:** `remote_src: true` khiến `copy` đọc nguồn trên host đích. Nếu nguồn nằm trên control node, để `copy` dùng `src` cục bộ và truyền file sang managed node theo cách mặc định.

## 14. Checklist trước khi triển khai thật

- [ ] Artifact đã được build, kiểm thử và phát hành trong kho được phê duyệt.
- [ ] Version và URL chỉ đúng một bản release, không phụ thuộc một alias `latest` có thể đổi.
- [ ] SHA-256 kỳ vọng được lấy từ manifest hoặc nguồn xác minh đáng tin cậy.
- [ ] `get_url` được truyền `checksum: 'sha256:...'` và không tắt xác minh TLS.
- [ ] Artifact được kiểm tra lại trên host đích trước khi cài đặt hoặc kích hoạt.
- [ ] Credential registry được bảo vệ bằng Vault/CI secrets/credential store; log không lộ token.
- [ ] Đường dẫn cache và release có quyền sở hữu, dung lượng và chính sách lưu giữ phù hợp.
- [ ] Đã hiểu tải diễn ra trên managed node hay controller, cùng những yêu cầu mạng tương ứng.
- [ ] Có bước thử trên môi trường đại diện, health check, triển khai từng nhóm và phương án rollback.
- [ ] Lần chạy lặp lại không tạo download hoặc thay đổi không cần thiết khi artifact đúng trạng thái.

## Tài liệu chính thức để tra cứu

- [Ansible `ansible.builtin.get_url`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/get_url_module.html): cú pháp tải HTTP(S), `checksum`, xác thực, hành vi `--check`.
- [Ansible `ansible.builtin.stat`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): lấy thuộc tính tệp và tính SHA-256 trên managed node.
- [Ansible `ansible.builtin.unarchive`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/unarchive_module.html): giải nén archive đã tải, sử dụng `remote_src`.

**Kết luận:** Triển khai đáng tin cậy bắt đầu bằng việc **xác định đúng artifact đã phát hành**, khóa version và digest, tải từ nguồn được phép, xác minh SHA-256 trên máy đích rồi mới kích hoạt bản mới. Cấu trúc playbook này giúp nhiều host nhận cùng một bản ứng dụng, phát hiện sớm lỗi nội dung và hỗ trợ truy vết hoặc rollback khi cần.
