# Quản lý thư mục phiên bản, liên kết hiện hành và quyền tệp khi triển khai ứng dụng bằng Ansible

Khi triển khai ứng dụng trực tiếp vào một thư mục cố định, chẳng hạn `/srv/www/shop`, việc ghi đè tệp trong lúc ứng dụng đang phục vụ có thể khiến người dùng thấy **một phần phiên bản cũ và một phần phiên bản mới**. Nếu bản mới lỗi, việc khôi phục bản trước cũng trở nên khó khăn. Một cách tổ chức phổ biến là đặt **mỗi bản phát hành vào một thư mục riêng** và dùng symbolic link `current` để chỉ đến bản đang được sử dụng.

Với Ansible, ta có thể tạo cấu trúc đó bằng `ansible.builtin.file`, đưa artifact vào bản phát hành bằng `ansible.builtin.copy` hoặc `ansible.builtin.unarchive`, xác minh bằng `ansible.builtin.stat` và chỉ **đổi liên kết `current` sau khi bản mới đã sẵn sàng**. Cần đồng thời thiết lập đúng `owner`, `group` và `mode`, vì đường dẫn có cấu trúc tốt vẫn có thể gây rủi ro nếu tiến trình ứng dụng được ghi vào mã nguồn hoặc người không có quyền đọc được bí mật.

Bài học thuộc chương **Triển khai ứng dụng** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Đây là bước áp dụng thực tế kiến thức về inventory, kết nối, playbook, module, biến Jinja2, roles và collections để tự động hóa triển khai trên nhiều máy một cách nhất quán, có thể kiểm tra thay đổi và quay lại phiên bản trước khi cần.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của các thư mục `releases/`, `shared/` và symbolic link `current`.
- Tạo thư mục phiên bản có tên an toàn, triển khai artifact vào đó và kiểm tra trước khi chuyển traffic.
- Dùng `ansible.builtin.file` với `state: directory`, `state: link`, `state: absent` và dùng `ansible.builtin.stat` để kiểm tra trạng thái đường dẫn.
- Hiểu khác biệt giữa quyền thư mục, quyền tệp thường và quyền của symlink trên Linux/POSIX.
- Thiết kế quyền `owner`, `group`, `mode` cho ứng dụng chỉ đọc và cho dữ liệu cần ghi.
- Hạn chế việc triển khai lại cùng mã phiên bản nhưng nội dung khác.
- Thực hiện rollback bằng cách trỏ `current` về một bản phát hành đã kiểm tra.
- Nhận biết giới hạn của chuyển symlink đối với tiến trình chạy lâu, nhiều máy và hệ thống tệp đặc biệt.

**Phạm vi ví dụ:** máy đích dùng Linux/POSIX, Ansible kết nối SSH và có quyền `become`; ví dụ chính là **website tĩnh do Nginx phục vụ**. Với Windows, cơ chế symbolic link và các module phù hợp khác nhau; không áp dụng nguyên xi các ví dụ `ansible.builtin.file` cho Windows.

## 2. Vì sao cần thư mục phiên bản?

### Cách triển khai ghi đè trực tiếp

~~~text
/srv/www/shop/
├── index.html
├── css/
├── js/
└── assets/
~~~

Khi phát hành mới, nếu copy `index.html` trước rồi mới copy JavaScript, trong khoảng thời gian đó trình duyệt có thể tải HTML mới nhưng nhận JavaScript cũ. Nếu nhiệm vụ copy thất bại giữa chừng, thư mục đang phục vụ ở trạng thái không hoàn chỉnh. Rollback đòi hỏi phải ghi đè lại nhiều tệp.

### Cách tổ chức theo bản phát hành

~~~text
/srv/www/shop/
├── releases/
│   ├── 2026.11.28-01/
│   │   ├── index.html
│   │   └── assets/
│   └── 2026.12.01-01/
│       ├── index.html
│       └── assets/
├── shared/
│   └── uploads/
└── current -> /srv/www/shop/releases/2026.12.01-01
~~~

Ý nghĩa:

| Thành phần | Chức năng | Nguyên tắc quản lý |
|---|---|---|
| `releases/<release_id>/` | Chứa nội dung ứng dụng của đúng một lần phát hành | Coi bản phát hành đã công bố là **bất biến**; không ghi đè nếu artifact thay đổi |
| `current` | Liên kết tượng trưng trỏ đến bản đang hoạt động | Chỉ cập nhật sau khi bản mới đã được chuẩn bị và kiểm tra |
| `shared/` | Dữ liệu phải sống qua nhiều lần triển khai như uploads | Quản lý riêng, không tự xóa khi dọn các bản cũ |
| `logs/`, nếu có | Đầu ra ghi trong lúc vận hành | Đặt ngoài mã nguồn bất biến; phân quyền và vòng đời log riêng |

Tên `releases`, `shared`, `current` là **quy ước**, không phải cú pháp đặc biệt của Ansible. Điểm cốt lõi là dịch vụ đọc qua đường dẫn ổn định `current`, trong khi nội dung của mỗi bản nằm ở một thư mục riêng.

Ví dụ cấu hình Nginx cho website tĩnh (giả sử server đã cài và đọc config này):

~~~nginx
server {
    listen 8080;
    server_name _;
    root /srv/www/shop/current;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

Khi `current` chuyển từ bản A sang bản B, các lần tra cứu đường dẫn mới có thể đi tới B mà không cần sửa `root`. Với ứng dụng chạy như tiến trình lâu dài (Node.js, Java, Python, systemd service), **đổi symlink không tự khởi động lại tiến trình**; phải kết hợp cơ chế restart/reload hoặc rollout thích hợp.

## 3. Trình tự triển khai an toàn

~~~mermaid
flowchart TD
    A["Xác định release_id và artifact"] --> B["Kiểm tra tên bản phát hành và checksum"]
    B --> C["Chuẩn bị releases/<release_id>"]
    C --> D["Copy/unarchive artifact và cấu hình quyền"]
    D --> E["Xác minh file, quyền và bài test trước cutover"]
    E --> F{"Bản phát hành hợp lệ?"}
    F -- Không --> X["Dừng: current vẫn trỏ bản cũ"]
    F -- Có --> G["Ghi nhận current trước đó"]
    G --> H["Đổi current sang release mới"]
    H --> I["Smoke test ứng dụng"]
    I --> J{"Đạt yêu cầu?"}
    J -- Có --> K["Ghi nhận phát hành và giám sát"]
    J -- Không --> L["Trỏ current về release cũ / rollback"]
~~~

Cần phân biệt **staging** và **cutover**:

1. **Staging:** tạo thư mục mới, đưa artifact và tài nguyên vào, đặt quyền và xác minh. Phần này không tác động đến `current` nên chưa công bố phiên bản.
2. **Cutover:** cập nhật symlink `current`. Đây là thời điểm đường dẫn ổn định bắt đầu dẫn tới bản mới.
3. **Verification:** kiểm tra HTTP hoặc healthcheck sau khi cutover; nếu lỗi, quay lại bản cũ.

Đừng để `current` trỏ tới thư mục chưa tạo hoặc còn đang tải lên. Đặc biệt, không sử dụng chung một `release_id` cho hai artifact khác nội dung.

## 4. Ba module cốt lõi để quản lý đường dẫn

### 4.1. `ansible.builtin.file`

Module `file` quản lý loại đối tượng trên hệ thống tệp và các thuộc tính của nó:

~~~yaml
- name: Tạo thư mục gốc của ứng dụng
  ansible.builtin.file:
    path: /srv/www/shop
    state: directory
    owner: root
    group: root
    mode: "0755"
~~~

Với `state: directory`, Ansible tạo thư mục nếu chưa có và điều chỉnh thuộc tính khi cần. Đặt `mode` trong dấu nháy để tránh cách phân tích số bát phân không nhất quán của YAML.

Để tạo hoặc thay đổi symbolic link:

~~~yaml
- name: Chuyển đường dẫn hiện hành sang bản mới
  ansible.builtin.file:
    src: /srv/www/shop/releases/2026.12.01-01
    dest: /srv/www/shop/current
    state: link
    follow: false
~~~

- `src`: đường dẫn **đích mà symlink sẽ trỏ tới**.
- `dest` hoặc `path`: **tên của symlink** được tạo/quản lý.
- `state: link`: yêu cầu đây là liên kết tượng trưng.
- `follow: false`: không đi theo symlink để thay đổi thuộc tính của đích. Điều này đặc biệt quan trọng khi kết hợp `file` với các tùy chọn thuộc tính.

Nếu `src` hoặc `dest` bị đảo, bạn có thể tạo liên kết sai vị trí. Hãy dùng đường dẫn tuyệt đối để dễ kiểm tra. Trên hệ thống POSIX, symlink có thể chứa đường dẫn tương đối; khi đó đường dẫn được hiểu **tương đối với vị trí của symlink**, không phải thư mục chạy playbook.

**Không tự ý thêm `force: true`.** Tùy chọn này cho phép tạo symlink dù source chưa tồn tại, hoặc thay thế một tệp thường tại vị trí symlink. Trong mô hình triển khai, tốt hơn là xác minh release mới đã tồn tại và từ chối nếu `current` đang là tệp/thư mục thật cần di chuyển theo kế hoạch riêng. Thay một symlink hiện có sang source khác không mặc nhiên đòi hỏi `force: true`.

### 4.2. `ansible.builtin.stat`

`stat` đọc metadata của tệp/thư mục trên máy đích, tương tự lệnh `stat` của Linux:

~~~yaml
- name: Xác định current đang là gì
  ansible.builtin.stat:
    path: /srv/www/shop/current
    follow: false
  register: current_before

- name: Dừng nếu current tồn tại nhưng không phải symlink
  ansible.builtin.assert:
    that:
      - not current_before.stat.exists or (current_before.stat.islnk | default(false))
    fail_msg: "current tồn tại dưới dạng khác symbolic link; cần xử lý thủ công."
~~~

Với `follow: false` (mặc định của `stat`), bạn kiểm tra chính symlink. Nếu `follow: true`, module có thể kiểm tra đối tượng mà liên kết trỏ tới thay vì bản thân liên kết; không thích hợp để ghi nhớ mục tiêu rollback.

Các trường thường dùng:

| Trường | Ý nghĩa |
|---|---|
| `stat.exists` | Đường dẫn tồn tại theo cách kiểm tra hiện tại |
| `stat.islnk` | Đối tượng là symbolic link |
| `stat.isdir` | Đối tượng là thư mục |
| `stat.isreg` | Đối tượng là file thường |
| `stat.lnk_source` | Đường dẫn đích của symlink, đã chuẩn hóa |
| `stat.lnk_target` | Chuỗi target gốc; nếu là đường dẫn tương đối thì vẫn tương đối |
| `stat.pw_name`, `stat.gr_name` | Chủ sở hữu và nhóm, nếu đọc được |
| `stat.mode` | Quyền dạng chuỗi bát phân (ví dụ `"0755"` hoặc `"0644"`) |
| `stat.checksum` | Checksum file nếu module tính được |

Các trường như `islnk`, `checksum` hoặc `lnk_source` có thể **không được trả về** khi path chưa tồn tại hoặc không phù hợp. Khi viết điều kiện, dùng `| default(false)` hoặc kiểm tra `is defined` thay vì luôn giả định mọi khóa đều tồn tại.

### 4.3. `ansible.builtin.copy` và `ansible.builtin.unarchive`

Sử dụng `copy` để chuyển file hoặc cây file từ control node sang managed node:

~~~yaml
- name: Đưa index.html vào release mới
  ansible.builtin.copy:
    src: "{{ playbook_dir }}/artifacts/site-2026.12.01-01/index.html"
    dest: /srv/www/shop/releases/2026.12.01-01/index.html
    owner: root
    group: root
    mode: "0644"
~~~

Mặc định `src` của `copy` nằm trên **control node**. Nếu cần giải nén artifact như `.tar.gz`, dùng `unarchive` với `remote_src: false` (mặc định) để đẩy tệp từ control node rồi giải nén trên target, hoặc `remote_src: true` khi archive đã nằm sẵn trên managed node. Phải biết cấu trúc archive trước khi giải nén để tránh tạo thêm một tầng thư mục ngoài ý muốn.

~~~yaml
- name: Giải nén bản phát hành vào thư mục đã tạo
  ansible.builtin.unarchive:
    src: "{{ playbook_dir }}/artifacts/site-2026.12.01-01.tar.gz"
    dest: /srv/www/shop/releases/2026.12.01-01
    remote_src: false
~~~

Ví dụ giả định archive chứa `index.html` và `assets/` trực tiếp ở cấp đầu, không thêm thư mục `site/`. Với archive từ nguồn không tin cậy, cần kiểm tra tên đường dẫn, symlink, quyền file và checksum trước khi triển khai; không giải nén tùy tiện dưới tài khoản có quyền cao.

**Không đặt `mode: "0755"` cho mọi tệp trong cây artifact chỉ để “cho chạy được”.** File cần thực thi, file HTML, secret và thư mục có quyền khác nhau. Chế độ quyền của artifact nên được kiểm soát trong quá trình build, hoặc áp dụng tách biệt theo loại tệp.

## 5. Ví dụ hoàn chỉnh: triển khai website tĩnh theo phiên bản

Ta xây một playbook chạy trên nhóm `webservers`. Giả định:

- Nginx đã cài và cấu hình `root /srv/www/shop/current`, phục vụ HTTP tại `127.0.0.1:8080` trên từng managed node.
- Ansible SSH được vào từng máy Linux, có thể `become: true` để ghi vào `/srv/www`.
- Control node có artifact `artifacts/site-2026.12.01-01/index.html`.
- Artifact là **tệp tĩnh không chứa secret**. Với secret/config riêng cần quyền và cách triển khai chặt hơn.
- Các bản phát hành đã công bố không được sửa nội dung dưới cùng `release_id`.

### Bước 1 — Tổ chức thư mục ở control node

~~~text
ansible-deploy/
├── ansible.cfg
├── inventory.ini
├── deploy.yml
└── artifacts/
    └── site-2026.12.01-01/
        └── index.html
~~~

Nội dung mẫu `artifacts/site-2026.12.01-01/index.html`:

~~~html
<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>Shop demo</title></head>
<body><h1>Release 2026.12.01-01</h1></body>
</html>
~~~

Inventory ví dụ, thay địa chỉ bằng máy thử nghiệm thật:

~~~ini
[webservers]
web01 ansible_host=192.0.2.10
web02 ansible_host=192.0.2.11
~~~

Các địa chỉ `192.0.2.0/24` được dành cho tài liệu minh họa, không phải máy có thể SSH vào trên Internet.

### Bước 2 — Playbook chuẩn bị, đối chiếu checksum và cập nhật symlink

Tệp `deploy.yml`:

~~~yaml
---
- name: Triển khai website tĩnh theo thư mục phiên bản
  hosts: webservers
  become: true
  serial: 1

  vars:
    app_root: /srv/www/shop
    release_id: "2026.12.01-01"
    release_dir: "{{ app_root }}/releases/{{ release_id }}"
    artifact_file: "{{ playbook_dir }}/artifacts/site-{{ release_id }}/index.html"

  tasks:
    - name: Kiểm tra release_id không chứa đường dẫn nguy hiểm
      ansible.builtin.assert:
        that:
          - release_id is match('^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')
        fail_msg: "release_id chỉ được gồm chữ, số, dấu chấm, gạch dưới và gạch nối."

    - name: Kiểm tra artifact nguồn trên control node
      ansible.builtin.stat:
        path: "{{ artifact_file }}"
        checksum_algorithm: sha256
      delegate_to: localhost
      become: false
      register: local_artifact

    - name: Đảm bảo artifact nguồn tồn tại và là file thường
      ansible.builtin.assert:
        that:
          - local_artifact.stat.exists
          - local_artifact.stat.isreg | default(false)
        fail_msg: "Không tìm thấy file artifact hợp lệ trên control node."

    - name: Kiểm tra artifact đã tồn tại trên managed node
      ansible.builtin.stat:
        path: "{{ release_dir }}/index.html"
        checksum_algorithm: sha256
        follow: false
      register: remote_artifact

    - name: Không cho tái sử dụng release_id với nội dung khác
      ansible.builtin.assert:
        that:
          - >
            not remote_artifact.stat.exists or
            (
              (remote_artifact.stat.isreg | default(false)) and
              (remote_artifact.stat.checksum == local_artifact.stat.checksum)
            )
        fail_msg: "Release ID đã tồn tại nhưng checksum khác; cần tạo release_id mới."

    - name: Tạo các thư mục chứa bản phát hành
      ansible.builtin.file:
        path: "{{ item }}"
        state: directory
        owner: root
        group: root
        mode: "0755"
      loop:
        - "{{ app_root }}"
        - "{{ app_root }}/releases"
        - "{{ release_dir }}"

    - name: Đưa artifact vào thư mục release
      ansible.builtin.copy:
        src: "{{ artifact_file }}"
        dest: "{{ release_dir }}/index.html"
        owner: root
        group: root
        mode: "0644"

    - name: Xác minh artifact sau khi copy
      ansible.builtin.stat:
        path: "{{ release_dir }}/index.html"
        checksum_algorithm: sha256
      register: staged_artifact

    - name: Xác nhận checksum trùng file nguồn
      ansible.builtin.assert:
        that:
          - staged_artifact.stat.isreg | default(false)
          - staged_artifact.stat.checksum == local_artifact.stat.checksum
        fail_msg: "Artifact trên managed node không đúng checksum."

    - name: Ghi lại trạng thái current trước cutover
      ansible.builtin.stat:
        path: "{{ app_root }}/current"
        follow: false
      register: current_before

    - name: Chặn thay thế nhầm file hoặc thư mục thật
      ansible.builtin.assert:
        that:
          - >
            not current_before.stat.exists or
            (current_before.stat.islnk | default(false))
        fail_msg: "current đã tồn tại nhưng không phải symlink."

    - name: Cập nhật current sau khi release đã sẵn sàng
      ansible.builtin.file:
        src: "{{ release_dir }}"
        dest: "{{ app_root }}/current"
        state: link
        follow: false
      register: current_switch

    - name: Thông báo kết quả cutover
      ansible.builtin.debug:
        msg:
          - "Release: {{ release_id }}"
          - "current changed: {{ current_switch.changed }}"
          - "Previous: {{ current_before.stat.lnk_source | default('none') }}"
~~~

**Điều quan trọng trong playbook:**

1. `release_id` được kiểm tra bằng biểu thức chính quy, ngăn dấu slash và các chuỗi path traversal. Trong triển khai thực tế, còn nên buộc nó khớp với mã artifact do pipeline cung cấp.
2. `stat` trên **localhost** lấy SHA-256 của artifact nguồn. `become: false` tránh cố nâng quyền trên control node chỉ để đọc file build.
3. `stat` trên managed node lấy SHA-256 nếu file đã tồn tại; nếu checksum khác, playbook dừng trước khi thay đổi `current`. Điều này thể hiện nguyên tắc **release ID bất biến**.
4. `file state: directory` tạo đầy đủ `app_root`, `releases` và bản phát hành. Chủ sở hữu root giúp ngăn tiến trình web bình thường tự ý sửa nội dung đã phát hành.
5. `copy` đặt file mới với quyền `0644`; Nginx có thể đọc file tĩnh qua các thư mục `0755`. Đây là lựa chọn cho **nội dung công khai**, không dành cho token hoặc private key.
6. Sau khi copy, playbook kiểm tra lại checksum trên managed node. Chỉ khi khớp mới ghi nhận và chuyển `current`.
7. `stat follow: false` kiểm tra `current` có đúng là symlink hay không, tránh thay thế nhầm một thư mục thật.
8. `serial: 1` giúp xử lý từng máy trong nhóm `webservers`; mỗi máy vẫn có symlink và trạng thái triển khai riêng.

**Giới hạn của ví dụ:** Playbook minh họa chỉ chuyển link sau khi staged artifact đạt checksum, chưa tự thực hiện smoke test và rollback ngay trong cùng playbook. Ở production, nên thêm kiểm tra sức khỏe trước và sau cutover, quản lý khóa chạy song song và triển khai tuần tự phù hợp với hệ thống cân bằng tải.

### Bước 3 — Chạy kiểm tra và triển khai

~~~bash
# Kiểm tra playbook hợp lệ về mặt cấu trúc
ansible-playbook -i inventory.ini deploy.yml --syntax-check

# Dự đoán thay đổi, xem phần diff được hỗ trợ
ansible-playbook -i inventory.ini deploy.yml --check --diff

# Triển khai lên các managed node
ansible-playbook -i inventory.ini deploy.yml
~~~

**Chú ý về `--check`:** check mode không thực sự tạo thư mục hoặc copy artifact. Nếu thư mục release chưa tồn tại, các task tiếp theo phụ thuộc vào nó có thể không kiểm tra được đầy đủ hoặc bị dừng do source của symlink chưa có. Đây là giới hạn của mô phỏng, không tự chứng minh playbook triển khai thật sai. Nên thử trên một máy staging có môi trường đúng trước khi phát hành.

Sau khi chạy thật, kiểm tra trên một managed node:

~~~bash
ls -ld /srv/www/shop /srv/www/shop/releases /srv/www/shop/current
readlink -f /srv/www/shop/current
ls -l /srv/www/shop/releases/2026.12.01-01/index.html
curl --fail http://127.0.0.1:8080/
~~~

Kết quả mong muốn là `current` trỏ tới `/srv/www/shop/releases/2026.12.01-01`, file `index.html` tồn tại, và HTTP trả nội dung ứng với bản phát hành mới. `curl` kiểm tra dịch vụ đã cấu hình; nếu Nginx chưa chạy hoặc chưa có server block, HTTP có thể không thành công dù bước quản lý đường dẫn đã đúng.

## 6. Hiểu quyền thư mục và quyền tệp trên Linux

Quyền trên Linux được mô tả bởi ba nhóm **user (u)**, **group (g)** và **others (o)**. Mỗi nhóm có ba bit: đọc `r=4`, ghi `w=2`, thực thi/traverse `x=1`.

| Mode | File thường | Thư mục |
|---|---|---|
| `"0644"` | Chủ sở hữu đọc/ghi; nhóm và others chỉ đọc | Thường **không phù hợp**: không có quyền traverse |
| `"0755"` | Chủ sở hữu đọc/ghi/chạy; nhóm và others đọc/chạy | Chủ sở hữu quản lý nội dung; nhóm/others được liệt kê và traverse |
| `"0750"` | Chủ sở hữu đọc/ghi/chạy; nhóm đọc/chạy; others không có quyền | Chỉ owner và group truy cập/traverse |
| `"0700"` | Chỉ owner đọc/ghi/chạy | Chỉ owner đọc/ghi/traverse |
| `"0640"` | Chủ sở hữu đọc/ghi; nhóm đọc; others không có quyền | Không phù hợp làm quyền thư mục |
| `"0600"` | Chỉ owner đọc/ghi | Không phù hợp làm quyền thư mục |

**Điểm dễ nhầm:** Trên **thư mục**, `x` nghĩa là có thể đi qua/truy cập các entry theo tên; `r` là khả năng đọc danh sách tên. Không có `x`, tiến trình thường không mở được file nằm sâu bên trong ngay cả khi file đó cho phép đọc.

Để Nginx đọc `/srv/www/shop/current/index.html`, tài khoản Nginx cần quyền traverse trên **tất cả thư mục cha** và quyền đọc `index.html`. Với nội dung website tĩnh công khai, thư mục `0755` và file `0644` là cấu hình phổ biến; với cấu hình riêng tư nên dùng nhóm dịch vụ và quyền hẹp hơn.

### Các trường `owner`, `group`, `mode`

~~~yaml
- name: Tạo thư mục cấu hình chỉ cho root và group của ứng dụng
  ansible.builtin.file:
    path: /etc/example-app
    state: directory
    owner: root
    group: appsvc
    mode: "0750"

- name: Triển khai file cấu hình không chứa secret công khai
  ansible.builtin.template:
    src: app.ini.j2
    dest: /etc/example-app/app.ini
    owner: root
    group: appsvc
    mode: "0640"
    backup: false
~~~

Ví dụ giả định group `appsvc` đã tồn tại và process của ứng dụng là thành viên nhóm đó. Trong production, group cần được tạo ở bước chuẩn bị tương ứng bằng `ansible.builtin.group` hoặc cơ chế quản lý tài khoản khác.

Các lựa chọn quyền phải phù hợp với **tài khoản chạy ứng dụng**, không phải chỉ tài khoản SSH của Ansible. `become: true` cho phép Ansible tạo/điều chỉnh file như root; nó không có nghĩa dịch vụ chạy bằng root.

### Tránh quyền quá rộng

Không dùng `0777` cho release, `0666` cho config hoặc chuyển toàn bộ mã nguồn sang owner của tiến trình web chỉ để sửa lỗi `Permission denied`. Điều đó có thể cho phép tiến trình bị xâm nhập sửa mã được thực thi ở lần chạy sau.

Tách quyền như sau:

~~~text
/srv/www/shop/
├── releases/         root:root   0755
│   └── <release_id>/ root:root   0755
│       └── index.html root:root  0644
└── shared/
    └── uploads/      appsvc:appsvc 0750
~~~

Nếu website tĩnh yêu cầu cho HTTP server đọc file tải lên, hãy cấu hình account/group và quyền tương ứng; `0750` chỉ hoạt động khi tiến trình đọc thuộc nhóm `appsvc`. Không mặc định tất cả ứng dụng đều cần ghi vào `shared/uploads`.

## 7. Quyền của symbolic link không giống quyền file đích

Trên nhiều hệ thống Linux, symlink thường hiển thị kiểu `lrwxrwxrwx`. Những bit này thường **không quyết định** một tiến trình có đọc được file đích hay không; quyền truy cập thực tế được kiểm tra trên các thư mục cha và đối tượng mà liên kết trỏ tới.

Ví dụ:

~~~text
lrwxrwxrwx ... current -> /srv/www/shop/releases/2026.12.01-01
drwxr-xr-x ... /srv/www/shop/releases/2026.12.01-01
-rw-r--r-- ... /srv/www/shop/releases/2026.12.01-01/index.html
~~~

Dù link hiện `777`, người dùng không tự nhiên có quyền sửa `index.html` nếu file thuộc root và không cho người đó ghi. Đặt `mode: "0755"` lên symlink cũng không phải cách bảo vệ thư mục release; tùy hệ thống và `follow`, thao tác mode có thể tác động **đích của link** hoặc không được hỗ trợ.

Vì vậy:

- Quản lý quyền **trực tiếp trên thư mục/tệp thực** bằng `file`, `copy`, `template`.
- Dùng `follow: false` khi muốn thao tác với **bản thân symlink** hoặc kiểm tra nó bằng `stat`.
- Không tạo bản phát hành là thư mục writable bởi tiến trình ứng dụng, trừ khi thật sự cần và đã kiểm soát.
- Đảm bảo người có quyền thay `current` được giới hạn, vì quyền cập nhật link có thể chuyển dịch vụ sang một cây file khác.

### Vì sao không đặt `force: true` vô điều kiện?

Giả sử hệ thống cũ đang có:

~~~text
/srv/www/shop/current/  (thư mục thật đang chứa dữ liệu)
~~~

Nếu automation không kiểm tra loại đối tượng, nó có thể gây hành vi ngoài dự kiến khi cố thay `current`. Playbook ví dụ **từ chối** nếu `current` tồn tại mà không phải symlink. Khi cần di chuyển hệ thống cũ, thực hiện migration: sao lưu dữ liệu, đưa thư mục cũ vào một release hợp lệ, xác nhận tính toàn vẹn rồi mới lập link.

## 8. Chọn và kiểm soát mã bản phát hành

Một `release_id` tốt cần **duy nhất, có thể tra cứu và không đổi ý nghĩa sau khi phát hành**.

Ví dụ:

- `2026.12.01-01`: ngày và thứ tự build.
- `v2.4.1-3f92c1a`: version tag cùng đoạn commit hash.
- `build-1842`: số build trong pipeline.

Không nên dùng `latest`, `new`, tên branch hoặc timestamp được tạo ngẫu nhiên trên **từng host** nếu mục tiêu là cùng một artifact cho cả nhóm. Với nhiều máy, CI nên chốt một release ID và một artifact duy nhất trước khi chạy.

### Vì sao checksum quan trọng?

Một bản phát hành không nên thay đổi nội dung sau khi đã được công bố:

~~~text
releases/v2.4.1/index.html  SHA-256 = AAA...
releases/v2.4.1/index.html  SHA-256 = BBB...  # Khác nội dung!
~~~

Nếu mã `v2.4.1` dùng cho hai file khác nhau, log và rollback không còn xác định rõ ứng dụng đang chạy mã nào. Playbook ở mục 5 dùng `ansible.builtin.stat` để chặn trường hợp này đối với file `index.html`.

Với **artifact nhiều file**, checksum chỉ một file không đủ. Cần kiểm tra **archive SHA-256**, manifest của build, chữ ký artifact hoặc checksum của toàn bộ nội dung đã giải nén trước khi đánh dấu release sẵn sàng. Tránh coi `release_id` là bằng chứng về toàn vẹn nếu pipeline không thực thi ràng buộc đó.

### Không tạo release ID từ đường dẫn người dùng nhập tự do

Đoạn YAML thiếu xác thực sau đây có thể nguy hiểm nếu `release_id` là `../../other-app`:

~~~yaml
# KHÔNG NÊN dùng nếu release_id chưa được kiểm soát
release_dir: "/srv/www/shop/releases/{{ release_id }}"
~~~

Hãy giới hạn ký tự ngay đầu playbook, hoặc tốt hơn nhận ID từ artifact/build đã được duyệt. Đặc biệt trước các task `state: absent`, phải kiểm tra đường dẫn đích được tính toán nằm dưới gốc release hợp lệ.

## 9. Thư mục `shared/`: tách dữ liệu sống khỏi mã phát hành

Ứng dụng thường cần dữ liệu thay đổi sau khi triển khai như upload, cache, session hay file do người dùng tạo. Nếu đặt chúng trong `releases/<id>/` thì khi chuyển `current`, dữ liệu có thể “biến mất” khỏi đường dẫn ứng dụng nhìn thấy hoặc bị xóa khi dọn release cũ.

Tách chúng ra:

~~~text
/srv/apps/catalog/
├── releases/
│   ├── v2.3.0/
│   └── v2.4.0/
├── shared/
│   ├── uploads/
│   └── runtime/
└── current -> /srv/apps/catalog/releases/v2.4.0
~~~

Tùy kiến trúc, có thể để ứng dụng đọc `/srv/apps/catalog/shared/uploads` trực tiếp qua biến cấu hình hoặc tạo symlink **bên trong mỗi release** tới nơi chia sẻ:

~~~yaml
- name: Tạo shared/uploads cho ứng dụng
  ansible.builtin.file:
    path: /srv/apps/catalog/shared/uploads
    state: directory
    owner: appsvc
    group: appsvc
    mode: "0750"

- name: Liên kết uploads trong một release đã chuẩn bị
  ansible.builtin.file:
    src: /srv/apps/catalog/shared/uploads
    dest: /srv/apps/catalog/releases/v2.4.0/uploads
    state: link
    follow: false
~~~

Ở đây giả định user/group `appsvc` tồn tại và thư mục `uploads` trong release chưa bị chiếm bởi file/thư mục khác. Nếu artifact đã đóng gói thư mục `uploads` thật, cần điều chỉnh build hoặc migration để không xung đột symlink.

**Không đặt secret mặc định trong thư mục `shared` với quyền rộng.** Config chứa token, key hoặc mật khẩu cần owner/group/mode cụ thể, có thể được nạp từ Ansible Vault hoặc secret manager phù hợp; dùng `no_log: true`, `diff: false` trên task tiêu thụ secret và kiểm soát dữ liệu ở đích.

## 10. Rollback bằng cách chuyển `current`

Với mô hình thư mục phiên bản, rollback không nhất thiết phải copy lại toàn bộ artifact. Nếu release cũ còn nguyên vẹn, có thể trỏ lại `current`:

~~~text
Trước khi rollback:
current -> releases/v2.4.1

Sau khi rollback:
current -> releases/v2.4.0
~~~

### Ví dụ playbook rollback có xác thực

Tệp `rollback.yml` dưới đây giả định bản cũ đã được lưu trên máy:

~~~yaml
---
- name: Quay lại bản phát hành trước
  hosts: webservers
  become: true
  serial: 1

  vars:
    app_root: /srv/www/shop
    rollback_id: "2026.11.28-01"
    rollback_dir: "{{ app_root }}/releases/{{ rollback_id }}"

  tasks:
    - name: Kiểm tra mã rollback hợp lệ
      ansible.builtin.assert:
        that:
          - rollback_id is match('^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$')

    - name: Kiểm tra thư mục release muốn phục hồi
      ansible.builtin.stat:
        path: "{{ rollback_dir }}"
        follow: false
      register: rollback_release

    - name: Chỉ rollback về thư mục đã có
      ansible.builtin.assert:
        that:
          - rollback_release.stat.isdir | default(false)
        fail_msg: "Không tìm thấy release để rollback."

    - name: Kiểm tra artifact trong release cũ
      ansible.builtin.stat:
        path: "{{ rollback_dir }}/index.html"
      register: rollback_artifact

    - name: Chỉ rollback về release có artifact cần thiết
      ansible.builtin.assert:
        that:
          - rollback_artifact.stat.isreg | default(false)
        fail_msg: "Release cũ thiếu index.html."

    - name: Đổi current về release trước
      ansible.builtin.file:
        src: "{{ rollback_dir }}"
        dest: "{{ app_root }}/current"
        state: link
        follow: false
~~~

Ví dụ chạy:

~~~bash
ansible-playbook -i inventory.ini rollback.yml \
  -e rollback_id=2026.11.28-01
~~~

Nếu một lần triển khai trước đó lưu `current_before.stat.lnk_source`, hãy dùng đường dẫn đó làm gợi ý rollback sau khi **xác minh nó thực sự nằm trong tập release được quản lý và còn nguyên vẹn**. Không tự động trỏ đến bất kỳ đường dẫn nào chỉ vì nó được đọc từ symlink cũ: người khác có thể đã thay đổi symlink ngoài Ansible.

### Rollback nhanh có đủ chưa?

Rollback đường dẫn chỉ khôi phục **nội dung được truy cập thông qua link**. Nó không tự:

- Khôi phục database schema hoặc dữ liệu bị migration của phiên bản mới sửa.
- Hoàn tác những tác dụng phụ từ job nền hoặc message queue.
- Khởi động lại tiến trình đang giữ code cũ/mới trong bộ nhớ.
- Quay lại phiên bản container/image hoặc cấu hình bên ngoài thư mục release.
- Đảm bảo yêu cầu người dùng đang xử lý dở sẽ không bị ảnh hưởng.

Với ứng dụng động, hãy thiết kế tương thích lùi cho migration và cơ chế healthcheck; có thể cần điều phối load balancer, restart systemd service hoặc rolling deployment. Với website tĩnh, xác minh HTTP và asset URL sau khi đổi link vẫn cần thiết.

## 11. Tính nguyên tử và thời điểm công bố bản mới

Thay `current` thường nhanh hơn thay toàn bộ nội dung ứng dụng. Trên filesystem POSIX hỗ trợ thao tác đổi tên nguyên tử và khi module sử dụng thao tác an toàn, việc thay liên kết có thể hạn chế thời điểm nhìn thấy trạng thái trung gian. `ansible.builtin.file` mặc định ưu tiên các thao tác atomic và có tùy chọn `unsafe_writes` trong trường hợp filesystem không hỗ trợ.

Tuy nhiên, **không hứa rằng mọi thao tác chuyển link luôn nguyên tử trong mọi môi trường**:

- Một mount đặc biệt, NFS, bind mount hoặc container filesystem có thể xử lý thao tác file khác với local filesystem.
- `unsafe_writes: true` cho phép fallback không an toàn khi atomic thất bại; điều đó làm tăng rủi ro race condition. Không bật nó mặc định.
- Chuyển từng máy bằng `serial: 1` không tạo chuyển đổi đồng thời trên cả cụm.
- Một request hoặc tiến trình có thể đã mở file trước cutover; nó vẫn có thể sử dụng nội dung cũ cho đến khi đóng file.
- Web server có cache hoặc ứng dụng chạy lâu có thể không nạp lại code chỉ vì symlink đã đổi.

Nếu cần đảm bảo mức độ gián đoạn thấp, phối hợp staging, healthcheck, connection draining, restart/reload phù hợp và cơ chế duy trì backward compatibility trong một khoảng thời gian.

## 12. Triển khai nhiều máy và trạng thái nhất quán

Ansible áp dụng trạng thái mong muốn lên từng managed node. Giả sử có ba máy:

~~~text
web01  current -> releases/v2.4.1
web02  current -> releases/v2.4.0
web03  current -> releases/v2.4.0
~~~

Nếu playbook có `serial: 1`, sự khác biệt tạm thời này có thể là **trạng thái chủ động** trong một rolling deployment. Nhưng nếu pipeline dừng giữa chừng, cụm có thể giữ nhiều phiên bản cho đến khi bạn hoàn tất hoặc rollback.

Một quy trình hợp lý:

1. Dựng artifact bất biến, ghi `release_id` và checksum một lần ở CI.
2. Triển khai bản mới lên nhóm staging và kiểm tra ứng dụng.
3. Trước khi chuyển production, kiểm tra môi trường đích, điều kiện tương thích và tài nguyên.
4. Đưa release đến từng máy hoặc nhóm nhỏ; kiểm tra sức khỏe sau mỗi đợt.
5. Chỉ tiếp tục với các máy còn lại khi đợt trước đạt yêu cầu.
6. Ghi nhận mapping `host -> release_id` để xử lý khi cần rollback.

Nếu dùng nhiều region, autoscaling hoặc load balancer, vòng đời release cần phối hợp thêm routing và cơ chế phát hiện phiên bản. `current` là symlink **trên từng máy**, không phải công tắc toàn cụm.

## 13. Dọn các bản phát hành cũ an toàn

Giữ nhiều release giúp rollback nhanh, nhưng số bản tăng mãi sẽ chiếm dung lượng. Tuy nhiên, xóa nhầm release mà `current` đang trỏ đến sẽ tạo symlink hỏng và làm dịch vụ lỗi.

### Bước khảo sát chỉ đọc

~~~yaml
- name: Liệt kê các thư mục release trên máy
  ansible.builtin.find:
    paths: /srv/www/shop/releases
    file_type: directory
    recurse: false
  register: release_directories

- name: Xem các đường dẫn phát hành đã tìm thấy
  ansible.builtin.debug:
    msg: "{{ release_directories.files | map(attribute='path') | list }}"
~~~

Sau đó cần xác minh tối thiểu:

- `current` đang trỏ tới thư mục nào trên **từng host**.
- Bản trước đó dành cho rollback là bản nào.
- Có tác vụ/symlink khác đang dùng bản phát hành cũ không.
- Chính sách lưu bản: theo số lượng, tuổi, dung lượng và yêu cầu audit.
- Đường dẫn xóa được xác minh nằm trong `<app_root>/releases/` và tương ứng release mong muốn.

### Vì sao `state: absent` cần kiểm soát đặc biệt?

~~~yaml
# VÍ DỤ MẪU: chỉ dùng khi đã xác nhận đường dẫn chính xác
- name: Xóa một release đã loại bỏ khỏi vòng đời
  ansible.builtin.file:
    path: /srv/www/shop/releases/2026.10.01-01
    state: absent
~~~

Với `state: absent`, nếu `path` là thư mục, Ansible **xóa đệ quy nội dung bên trong**. Do đó, không dùng `state: absent` với biến đường dẫn chưa kiểm tra, không dùng wildcard rộng để xóa hàng loạt khi chưa có tập bảo vệ và không xóa release đang chạy hoặc được giữ lại cho rollback.

**`shared/` không thuộc phạm vi dọn release.** Thư mục upload, dữ liệu ứng dụng, log vận hành và secret cần chính sách lưu/xóa riêng.

## 14. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| `current` là symlink nhưng Nginx trả 404 | Link trỏ sai release, thiếu `index.html`, quyền trên thư mục cha không đủ | `readlink -f`, `stat`, `ls -ld` từng thư mục, kiểm tra Nginx root |
| Task tạo link thất bại | `src` không tồn tại hoặc `current` đang là thư mục/file thật | Dùng `stat` trước; xử lý migration, không tự `force` |
| Website vẫn hiện bản cũ sau khi đổi link | Cache/CDN, Nginx config khác, asset cache hoặc tiến trình chưa reload | Kiểm tra URL/backend/headers và quy trình restart/cache |
| Chạy playbook lần hai báo `changed` | Artifact bị thay đổi dưới cùng release ID, mode/owner sai, task không idempotent | Kiểm tra checksum, quyền và tránh `touch` không cần thiết |
| `Permission denied` | Tiến trình không có traverse trên cha hoặc read trên file | Kiểm tra toàn bộ đường dẫn, user/group service, ACL/SELinux |
| Tạo file với mode không như mong muốn | `mode` nhập dưới dạng số YAML không chuẩn | Dùng chuỗi `"0755"`, `"0644"` |
| Source tồn tại nhưng `copy` không tìm được | `src` nằm nhầm trên managed node thay vì control node | Xem `playbook_dir`, `delegate_to` và `remote_src` khi phù hợp |
| `--check` thất bại ở task tạo link | Release chưa được tạo thật trong check mode | Kiểm tra syntax và thử trên staging có điều kiện chính xác |
| Rollback vẫn lỗi | Database migration không tương thích, process cũ/chưa restart, hoặc artifact cũ hỏng | Kiểm tra health, lưu artifact, lập phương án rollback nhiều tầng |
| Dọn release làm gián đoạn website | Xóa mục tiêu của `current` hoặc bản cần rollback | Kiểm tra mọi symlink và danh sách giữ lại trước khi xóa |
| Đặt owner của toàn bộ release là user ứng dụng | Ứng dụng có quyền tự sửa code/runtime | Tách mã chỉ đọc với `shared` writable và giới hạn tài khoản |

### Trường hợp đặc biệt: ACL và SELinux

Quyền POSIX `owner/group/mode` không phải lớp kiểm soát duy nhất. Linux có thể dùng ACL, SELinux hoặc AppArmor; có thể thấy file là `0644` nhưng dịch vụ vẫn không truy cập được do chính sách bảo mật khác. Cần kiểm tra ngữ cảnh SELinux và policy phù hợp, thay vì “sửa nhanh” bằng `chmod 777` hoặc vô hiệu hóa kiểm soát bảo mật.

## 15. Checklist trước khi chuyển `current`

| Câu hỏi kiểm tra | Mục đích |
|---|---|
| `release_id` có an toàn và gắn với đúng artifact/commit? | Tránh path traversal và nhầm bản |
| Artifact đã vào thư mục riêng, đúng cấu trúc? | Tránh xuất bản release còn thiếu file |
| Checksum/manifest có khớp artifact được duyệt? | Đảm bảo tính toàn vẹn |
| Release đã có quyền owner/group/mode phù hợp? | Ứng dụng đọc được nhưng không tự sửa mã |
| `current` là symlink hoặc chưa tồn tại? | Không ghi đè nhầm thư mục cũ |
| Đã ghi nhớ mục tiêu hiện tại để rollback? | Quay lại nhanh nếu cần |
| Có healthcheck trước/sau switch? | Phát hiện bản phát hành lỗi |
| Có cơ chế restart/reload cho ứng dụng động? | Tiến trình thực sự nạp bản mới |
| Đã xác định giới hạn phụ thuộc DB/shared state? | Tránh rollback không tương thích |
| Đã kiểm tra `--syntax-check`, staging và khả năng xem trước thay đổi? | Giảm lỗi vận hành |

Không nên coi lệnh `ansible-playbook --check --diff` là xác nhận tuyệt đối: check mode có giới hạn mô phỏng, còn diff có thể lộ dữ liệu nhạy cảm nếu task render config chứa secret. Với task secret, dùng `no_log: true` và `diff: false` phù hợp với chính sách bảo vệ dữ liệu.

## 16. Bài thực hành

### Bài 1 — Tạo cây release tối thiểu

Từ một máy thử nghiệm, dùng `ansible.builtin.file` tạo:

~~~text
/srv/www/demo/
├── releases/
│   ├── v1/
│   └── v2/
└── current -> /srv/www/demo/releases/v1
~~~

Đặt quyền thư mục `0755`, đặt `index.html` của v1 và v2 là `0644`. Chạy playbook hai lần, kiểm tra lần thứ hai có thay đổi ngoài dự kiến không. Sau đó chuyển `current` sang v2 mà không xóa v1.

### Bài 2 — Ngăn release ID thay đổi nội dung

Dùng playbook ví dụ ở mục 5. Thay nội dung file artifact **mà giữ nguyên `release_id`**, chạy lại và dự đoán task nào chặn triển khai. Giải thích vì sao hành vi này quan trọng khi cần rollback hoặc điều tra sự cố trên nhiều máy.

### Bài 3 — Phân tích quyền truy cập

Một release có:

~~~text
drwx------ root root /srv/www/demo/releases/v2
-rw-r--r-- root root /srv/www/demo/releases/v2/index.html
~~~

Nginx chạy dưới một user không phải root. Tại sao `index.html` là `0644` mà Nginx vẫn không đọc được? Hãy đề xuất quyền thư mục phù hợp với website tĩnh và chỉ ra tình huống nào cần group riêng.

### Bài 4 — Thiết kế rollback

Giả sử `current -> releases/v3` và bản `v3` trả lỗi HTTP 500, còn `v2` vẫn đầy đủ. Viết các task `stat`, `assert` và `file state: link` để quay lại v2. Nêu vì sao đổi symlink không hoàn tác được schema database đã thay đổi.

### Bài 5 — Phân biệt dữ liệu bất biến và dữ liệu dùng chung

Một ứng dụng lưu ảnh tải lên dưới `releases/v3/uploads` và triển khai v4. Điều gì có thể xảy ra với ảnh cũ? Hãy thiết kế vị trí `shared/uploads`, group/mode phù hợp và đường dẫn mà ứng dụng dùng để truy cập dữ liệu.

### Câu hỏi ôn tập

1. Tại sao cần copy artifact hoàn chỉnh trước khi đổi `current`?
2. `src` và `dest` nghĩa là gì khi `state: link`?
3. Vì sao nên dùng `follow: false` khi kiểm tra `current`?
4. Sự khác biệt giữa `0755` của thư mục và `0644` của file là gì?
5. Điều gì xảy ra khi tái sử dụng cùng `release_id` với artifact khác nội dung?
6. Vì sao không đặt toàn bộ mã nguồn dưới quyền ghi của user chạy ứng dụng?
7. `serial: 1` có bảo đảm cả cụm chuyển phiên bản đồng thời không?
8. Rollback symlink có giúp rollback database migration không?

**Gợi ý đáp án:** (1) tránh phục vụ bản phát hành chưa hoàn chỉnh; (2) `src` là target, `dest` là liên kết được tạo; (3) để đọc thông tin chính link chứ không theo target; (4) `x` trên thư mục cho traverse, file thường cần `r` để đọc; (5) phá nguyên tắc bất biến và khả năng truy vết; (6) tăng rủi ro sửa mã sau khi tiến trình bị xâm nhập; (7) không, từng máy được cập nhật lần lượt; (8) không.

## 17. Kết luận

Tổ chức `releases/<id>` kết hợp `current` giúp triển khai ứng dụng có cấu trúc, tách rõ **chuẩn bị artifact** với **công bố phiên bản** và giữ lại khả năng quay về bản cũ. Với Ansible, các thao tác chính là tạo thư mục bằng `file`, copy/unarchive artifact, dùng `stat` và checksum để xác minh, rồi cập nhật symbolic link sau cùng.

Quyền tệp phải được thiết kế cho **từng loại đối tượng**: release chứa mã nên hạn chế quyền ghi, file tĩnh cho dịch vụ đọc, file chứa bí mật có quyền hẹp, còn dữ liệu cần ghi được tách vào `shared`. Khi vận hành nhiều máy, bổ sung healthcheck, triển khai theo đợt, ghi nhận bản phát hành, quản lý tiến trình và kế hoạch rollback. Đó là cách dùng Ansible để chuyển từ “copy file lên máy” sang một quy trình triển khai có thể kiểm tra, lặp lại và kiểm soát được.

## Tài liệu chính thức để đọc thêm

- [Ansible — `ansible.builtin.file`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html): quản lý thư mục, symlink, quyền POSIX, `force`, `follow`, `unsafe_writes`.
- [Ansible — `ansible.builtin.stat`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): kiểm tra loại file, symlink, quyền và checksum.
- [Ansible — `ansible.builtin.copy`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html): triển khai file và đặt owner/group/mode.
- [Ansible — `ansible.builtin.unarchive`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/unarchive_module.html): giải nén artifact, xử lý `remote_src`.
- [Ansible — `ansible.builtin.find`](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/find_module.html): liệt kê bản phát hành trước khi dọn dẹp.
- [Ansible — Check mode và diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): kiểm tra thay đổi trước khi áp dụng và giới hạn mô phỏng.
- [Ansible — Controlling playbook execution](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): tham số `serial` khi triển khai từng máy.
