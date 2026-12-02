# Quản lý gói nén bằng `archive` hoặc `unarchive` theo collection cung cấp

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt thao tác **tạo gói nén** bằng `community.general.archive` và **giải nén** bằng `ansible.builtin.unarchive`; xác định module nào thuộc `ansible-core` và module nào đến từ collection bổ sung.
- Chọn đúng nguồn và đích trên **control node** hoặc **managed node**, đặc biệt hiểu tác dụng của `remote_src` khi giải nén.
- Phân biệt archive như `.tar.gz`, `.tar.xz`, `.zip` với một tệp chỉ được nén như `.gz`; tránh đưa định dạng không tương thích cho `unarchive`.
- Viết playbook tạo, kiểm tra và giải nén một gói tệp; giữ nguyên dữ liệu nguồn và phân biệt dự đoán thay đổi với áp dụng thật.
- Quản lý collection, chương trình phụ thuộc, quyền tệp, đường dẫn, checksum và chính sách xử lý gói nén khi triển khai nhiều host.
- Chẩn đoán lỗi thiếu collection, thiếu công cụ giải nén, sai `src`/`dest`, sai quyền, `creates` hoặc định dạng nén.

## 1. Hai hướng của quá trình quản lý gói nén

Trong quản trị hạ tầng, **archive** là một tệp chứa nhiều tệp/thư mục cùng cấu trúc và metadata phù hợp. **Compression** là giảm kích thước dữ liệu; hai khái niệm có thể kết hợp hoặc tách biệt.

Ví dụ cần đóng gói thư mục cấu hình ứng dụng, chuyển một artifact đã kiểm thử sang máy đích hoặc giải nén bản phát hành phần mềm. Với Ansible, hai thao tác có tên gần giống nhưng thuộc hai nguồn khác nhau:

| Công việc | FQCN cần dùng | Nguồn cung cấp | Hành vi chính |
| --- | --- | --- | --- |
| Tạo gói từ file/thư mục | `community.general.archive` | Collection `community.general` | Đọc `path` và tạo gói ở `dest` trên **host chạy module** |
| Giải nén gói đã có | `ansible.builtin.unarchive` | `ansible-core`, collection tổng hợp `ansible.builtin` | Có thể chuyển gói từ controller rồi giải nén trên managed node hoặc dùng gói đã ở đó |
| Tải artifact qua HTTP(S) trước khi giải nén | `ansible.builtin.get_url` | `ansible-core` | Tải về host đích, có thể kiểm tra checksum, sau đó dùng `unarchive` |
| Chuyển một tệp archive từ managed node về controller | `ansible.builtin.fetch` | `ansible-core` | Lấy gói từ host đích về máy điều khiển khi cần lưu trữ tập trung |

FQCN (*Fully Qualified Collection Name*) có dạng `namespace.collection.module`. Viết tên đầy đủ giúp người đọc xác định nguồn module và tránh xung đột với module tên ngắn trong collection khác.

```text
                 Kho luu tru / source cua du an
                             |
                             v
                    Managed node A
                  /srv/app/config/
                             |
                community.general.archive
                             v
                  /var/backups/app.tar.gz
                             |
                 co the fetch ve controller
                             |
                hoac chuyen qua noi luu tru artifact
                             |
                             v
                   Managed node B
                  /tmp/app.tar.gz
                             |
                 ansible.builtin.unarchive
                             v
                  /opt/app/ (thu muc da tao truoc)
```

**Chú ý:** sơ đồ thể hiện một quy trình có thể thiết kế, không có nghĩa `archive` tự chuyển artifact từ host A sang B. Module `archive` tạo gói **tại host đang chạy task**; muốn chuyển qua host khác phải có bước truyền/lưu trữ riêng.

## 2. Xác định module theo collection và phiên bản

### 2.1. Vì sao `archive` có thể bị báo không tìm thấy?

`ansible.builtin.unarchive` thuộc `ansible-core` nên có trong các bản cài Ansible dùng lõi đó. Ngược lại, `community.general.archive` **không được đóng gói trong `ansible-core`**; nó có trong collection `community.general` và có thể đi kèm gói cộng đồng `ansible`.

Máy đã cài `ansible-core` nhưng chưa cài collection có thể chạy `unarchive` mà không tìm được `archive`.

Kiểm tra từ đúng môi trường sẽ chạy playbook:

```bash
ansible --version
ansible-galaxy collection list
ansible-doc -t module ansible.builtin.unarchive
ansible-doc -t module community.general.archive
```

Nếu lệnh `ansible-doc` cuối không tìm thấy module, trước tiên kiểm tra collection đã được cài **trong môi trường thực thi** chưa:

```bash
ansible-galaxy collection install community.general
ansible-galaxy collection list community.general
ansible-doc -t module community.general.archive
```

Phiên bản `community.general` phải tương thích với phiên bản `ansible-core` đang sử dụng. Không suy ra tính tương thích chỉ từ tên collection hoặc việc module xuất hiện trong tài liệu. Ví dụ, nhánh `community.general` 14.x yêu cầu `ansible-core` tương thích theo metadata của collection; hãy đọc thông tin phát hành của phiên bản đã chọn.

### 2.2. Ghi rõ phụ thuộc trong dự án

Thay vì chỉ cài collection trên laptop, khai báo trong `requirements.yml`:

```yaml
---
collections:
  - name: community.general
    version: "14.0.1"
```

Đây là **một phiên bản minh họa được chốt**, không phải yêu cầu bắt buộc cho mọi dự án. Hãy chọn bản đã thử nghiệm và tương thích với `ansible-core` của môi trường bạn vận hành.

Cài:

```bash
ansible-galaxy collection install -r requirements.yml
```

Trong CI/CD và Ansible Automation Platform, collection và thư viện liên quan cần có trong **execution environment** dùng chạy job. Cài collection vào máy phát triển không tự cài nó vào container của Automation Controller.

### 2.3. Nguồn module phụ thuộc hệ điều hành

Bài tập thực hành dùng các máy Linux/Unix qua kết nối SSH hoặc `localhost`; `ansible.builtin.unarchive` dành cho đích tương thích POSIX. Với Windows, cần xem module phù hợp như `community.windows.win_unzip` và các collection/phụ thuộc của Windows, thay vì mặc định gói của Linux sẽ hoạt động nguyên vẹn.

| Tình huống | Lựa chọn phù hợp |
| --- | --- |
| Đóng gói log/tệp cấu hình ngay trên Linux server | `community.general.archive` |
| Giải nén `.tar.gz` hoặc `.zip` trên Linux server | `ansible.builtin.unarchive` |
| Đóng gói ở controller trước, rồi giải nén ở nhiều Linux host | Tạo gói ở controller, `unarchive` mặc định chuyển từ controller đến từng host |
| Artifact đã ở server hoặc đã tải bằng `get_url` | `unarchive` với `remote_src: true` |
| Windows với file ZIP | Dùng module giải nén dành cho Windows, ví dụ `community.windows.win_unzip` |

## 3. Phân biệt archive và compression

Dạng đuôi file không phải lúc nào cũng đủ để hiểu cấu trúc bên trong. Hãy xem điểm khác biệt:

| Định dạng | Bản chất | Có thể chứa nhiều tệp? | Dùng trực tiếp với `unarchive`? |
| --- | --- | --- | --- |
| `.tar` | Archive không nén | Có | Có, khi có công cụ tar phù hợp |
| `.tar.gz` / `.tgz` | Archive tar được nén gzip | Có | Có |
| `.tar.bz2` | Tar được nén bzip2 | Có | Có |
| `.tar.xz` | Tar được nén xz | Có | Có |
| `.tar.zst` | Tar được nén zstd | Có | Có nếu đủ phiên bản và công cụ tương ứng |
| `.zip` | Archive ZIP, có thể nén từng mục | Có | Có nếu có tiện ích ZIP phù hợp |
| `.gz` chỉ chứa một luồng dữ liệu | Nén gzip **không kèm cấu trúc archive** | Thông thường chỉ một tệp | **Không** |
| `.xz` / `.bz2` nén một tệp đơn | Tệp nén không chứa archive tar | Thông thường chỉ một tệp | **Không** |

Module `unarchive` giải nén **archive**, không tự giải mọi file có đuôi nén. Nếu cần dùng `unarchive` cho một file nguồn đơn lẻ được nén bằng `community.general.archive`, hãy bảo đảm file đầu ra thật sự chứa cấu trúc archive, ví dụ sử dụng `force_archive: true`.

Ví dụ tạo một file chỉ nén và một archive gồm một file:

```yaml
# Chi nen du lieu cua mot file; KHONG phai tar archive
- name: Compress a single file into gzip
  community.general.archive:
    path: /tmp/example/config.ini
    dest: /tmp/example/config.ini.gz
    format: gz

# Tao mot tar.gz archive, ngay ca khi chi co mot file
- name: Create a tar.gz archive with one file
  community.general.archive:
    path: /tmp/example/config.ini
    dest: /tmp/example/config.tar.gz
    format: gz
    force_archive: true
```

Hai task chỉ minh họa cú pháp; các đường dẫn đầu vào và thư mục đích phải tồn tại. Trong thực tế, cần xác nhận gói đầu ra bằng tiện ích đọc archive hoặc các bước kiểm tra thích hợp.

## 4. Tạo gói với `community.general.archive`

### 4.1. Các tham số thường dùng

| Tham số | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `path` | Đường dẫn file, thư mục, glob hoặc danh sách đường dẫn cần đóng gói trên host đích | Là tham số bắt buộc; phải tồn tại và có quyền đọc |
| `dest` | Đường dẫn file archive được tạo trên host chạy module | **Thư mục cha của dest phải tồn tại**; module không tự tạo toàn bộ cây thư mục |
| `format` | Kiểu archive/nén, ví dụ `gz`, `zip`, `bz2`, `xz`, `tar`, `zstd` | Khả năng hỗ trợ và phụ thuộc phụ thuộc phiên bản collection |
| `exclude_path` | Loại các nguồn khi mở rộng `path` hoặc glob | Khác với `exclusion_patterns` |
| `exclusion_patterns` | Loại các file/thư mục bên trong những nguồn đã chọn | Dùng để bỏ các tệp tạm, cache hoặc dữ liệu không cần đưa vào gói |
| `remove` | Xóa file/thư mục nguồn **sau khi thêm vào gói** | Mặc định `false`; có nguy cơ mất dữ liệu nếu bật |
| `force_archive` | Buộc tạo archive khi `path` chỉ một file | Quan trọng nếu về sau dùng `unarchive` |
| `owner`, `group`, `mode` | Quyền và chủ sở hữu của tệp archive | Dùng mode dạng chuỗi như `"0640"` |

Đường dẫn `path` và `dest` đều nằm trên **host được quản lý** khi task chạy bình thường. Module `archive` không tự gửi artifact về control node. Nếu dùng `delegate_to: localhost`, nó chạy ở nơi được delegate; khi đó cần kiểm tra lại đường dẫn tương ứng với nơi thực thi.

### 4.2. Ví dụ nén thư mục cấu hình

Giả sử máy đích đã có `/etc/example-app` và `/var/backups/example-app`:

```yaml
- name: Back up the application configuration
  community.general.archive:
    path: /etc/example-app
    dest: /var/backups/example-app/config.tar.gz
    format: gz
    mode: "0640"
```

Task này nén nội dung từ thư mục `/etc/example-app` vào `config.tar.gz` trên **cùng host**. Nó có thể cần `become: true` nếu tài khoản kết nối không đọc được dữ liệu cấu hình hoặc không ghi được đường dẫn backup.

Khi đóng gói trên nhiều host, mỗi host có một file archive cùng tên trên **hệ thống tệp riêng**. Không tự động có một archive tổng hợp duy nhất ở controller.

### 4.3. Dùng `zip` và loại các tệp không cần thiết

```yaml
- name: Create a ZIP package without temporary files
  community.general.archive:
    path: /srv/example-app/config
    dest: /var/backups/example-app/config.zip
    format: zip
    exclusion_patterns:
      - "*.tmp"
      - "*.bak"
    mode: "0640"
```

`exclude_path` dùng để loại các đường dẫn nguồn khi mở rộng `path`; `exclusion_patterns` dùng để loại các file/thư mục nằm trong các đường dẫn nguồn đã chọn. Hãy xem tài liệu module và kiểm tra danh sách mục trong archive, nhất là với glob phức tạp.

### 4.4. Lưu ý về `remove: true`

Ví dụ sau **có xóa dữ liệu nguồn** sau khi đưa vào gói:

```yaml
# Chi su dung khi da xac minh quy trinh luu tru va phuc hoi
- name: Move archived logs into an archive
  community.general.archive:
    path: /var/log/example-app/rotated
    dest: /var/backups/example-app/rotated.tar.gz
    format: gz
    remove: true
```

Đây là ví dụ về tham số, **không phải cách dùng được khuyến nghị khi học trên máy thật**. Chỉ bật sau khi đã xác nhận gói hoàn chỉnh, nơi lưu trữ an toàn và khả năng phục hồi; trong đa số tác vụ quản trị thông thường, giữ mặc định `remove: false`.

### 4.5. Check mode và tính ổn định của artifact

Theo tài liệu module, `community.general.archive` hỗ trợ `check_mode`; kết quả báo `changed` trong check mode là **dự đoán**, không phải một bản archive được tạo. Module không có diff mode đầy đủ cho nội dung nén.

Một điểm cần hiểu là hai archive tạo từ nội dung giống nhau **không được bảo đảm có byte giống hệt nhau**: metadata như thời gian, chủ sở hữu, quyền và thứ tự thành viên có thể ảnh hưởng kết quả. Vì vậy, không thể mặc định dùng checksum của hai file archive để kết luận nội dung logic đã thay đổi hay chưa. Nếu quy trình yêu cầu artifact có thể tái tạo byte-for-byte, cần thiết kế riêng quy trình đóng gói có chuẩn hóa metadata và thứ tự.

## 5. Giải nén với `ansible.builtin.unarchive`

### 5.1. Các tham số quan trọng

| Tham số | Ý nghĩa | Điều cần chú ý |
| --- | --- | --- |
| `src` | Đường dẫn archive nguồn | Mặc định là file trên controller, trừ khi bật `remote_src` |
| `dest` | Thư mục đích cần giải nén trên managed node | **Thư mục phải tồn tại trước** khi chạy `unarchive` |
| `remote_src` | `false`: chuyển từ controller; `true`: lấy archive sẵn ở managed node | Cực kỳ quan trọng khi file đã được tải trên server |
| `creates` | Nếu đường dẫn tuyệt đối đã tồn tại thì bỏ qua bước giải nén | Đường dẫn phải nằm **bên dưới `dest`**; không theo dõi nội dung mới của archive |
| `list_files` | Trả danh sách file trong archive khi được hỗ trợ | Giúp kiểm tra gói và đường dẫn sau giải nén |
| `exclude` / `include` | Chọn hoặc loại trừ những mục trong archive | Hai tùy chọn không dùng đồng thời |
| `keep_newer` | Giữ file đích mới hơn file trong archive | Phải hiểu tác động tới tính hội tụ khi cập nhật |
| `owner` / `group` / `mode` | Thiết lập metadata tệp theo khả năng module | Phải xem quyền và metadata từ archive |
| `extra_opts` | Truyền tùy chọn bổ sung cho tiện ích giải nén | Phụ thuộc loại archive và công cụ thực thi |

Không nên dùng `copy: false` của `unarchive` trong playbook mới; tham số `copy` đã được thay thế bởi `remote_src`.

### 5.2. Archive nằm trên control node

Giả sử thư mục dự án có file `files/release.tar.gz` và máy đích đã có `/opt/example-app`:

```yaml
- name: Ensure extraction directory exists
  ansible.builtin.file:
    path: /opt/example-app
    state: directory
    mode: "0755"
  become: true

- name: Transfer and extract an archive from the controller
  ansible.builtin.unarchive:
    src: files/release.tar.gz
    dest: /opt/example-app
    remote_src: false
  become: true
```

Với `remote_src: false` (mặc định), Ansible lấy archive từ controller, chuyển đến host đích và giải nén. Tham số `src` có thể dùng đường dẫn phù hợp cấu trúc playbook/role; nếu bị lỗi, hãy kiểm tra cách Ansible tìm file theo các thư mục `files` và đường dẫn tìm kiếm thực tế.

Nếu bạn triển khai cùng gói tới 50 máy, Ansible sẽ xử lý việc chuyển và giải nén đối với từng host được chọn. Đây là khác biệt lớn so với `archive` tạo gói trên chính host được điều khiển.

### 5.3. Archive đã nằm ở managed node

Giả sử bạn vừa tải archive vào `/var/cache/example-app/release.tar.gz` trên mỗi server:

```yaml
- name: Extract an archive already on the managed node
  ansible.builtin.unarchive:
    src: /var/cache/example-app/release.tar.gz
    dest: /opt/example-app
    remote_src: true
  become: true
```

Ở đây, `remote_src: true` báo cho Ansible rằng **đọc file nguồn trên managed node**. Nếu quên tùy chọn này, Ansible có thể tìm file cùng đường dẫn trên controller rồi báo `Could not find or access`.

### 5.4. Tải artifact với checksum rồi giải nén

Nếu artifact đến từ máy chủ phát hành, nên tách **bước tải và xác minh** khỏi bước giải nén:

```yaml
- name: Download a verified application archive
  ansible.builtin.get_url:
    url: "https://artifacts.example.internal/releases/app-1.2.3.tar.gz"
    dest: /var/cache/example-app/app-1.2.3.tar.gz
    checksum: "sha256:{{ release_sha256 }}"
    mode: "0640"

- name: Unpack the verified application archive
  ansible.builtin.unarchive:
    src: /var/cache/example-app/app-1.2.3.tar.gz
    dest: /opt/example-app/releases/1.2.3
    remote_src: true
```

Ví dụ này giả định các thư mục đích đã được tạo trước, URL thuộc hạ tầng thật của tổ chức và `release_sha256` là hash tin cậy lấy từ kênh phát hành riêng. Địa chỉ URL chỉ để minh họa, không phải endpoint có thể chạy ngay.

Module `unarchive` cũng có trường hợp lấy URL trực tiếp khi `remote_src: true`, nhưng tách `get_url` giúp bạn kiểm soát checksum, retry và điều kiện tải. Không vô hiệu hóa xác thực TLS để xử lý lỗi chứng chỉ mà chưa hiểu nguyên nhân.

### 5.5. `creates` và chiến lược triển khai theo phiên bản

Để bỏ qua giải nén nếu kết quả đã hiện diện:

```yaml
- name: Extract a specific release only once
  ansible.builtin.unarchive:
    src: /var/cache/example-app/app-1.2.3.tar.gz
    dest: /opt/example-app/releases/1.2.3
    remote_src: true
    creates: /opt/example-app/releases/1.2.3/bin/example-app
```

Tham số `creates` yêu cầu **đường dẫn tuyệt đối bên trong `dest`**, thường là một file mà chính archive tạo ra. Nếu file đó tồn tại, module bỏ qua thao tác giải nén, bất kể nội dung archive nguồn đã thay đổi như thế nào.

Do đó, `creates` không phải kiểm tra checksum hay kiểm tra toàn bộ nội dung. Nếu artifact mới vẫn sử dụng đường dẫn marker cũ, playbook có thể bỏ qua bản cập nhật. Một cách thiết kế dễ kiểm soát hơn là dùng **thư mục release có phiên bản riêng**, kiểm tra artifact rồi chuyển liên kết/current release sau khi triển khai và kiểm thử thành công.

## 6. Hệ điều hành và phụ thuộc khi giải nén

Khác với nhiều module thao tác metadata, giải nén có thể cần **tiện ích hệ điều hành** trên máy đích. Tài liệu `ansible.builtin.unarchive` nêu các công cụ như `gtar`/`unzip`, `zipinfo` và `zstd` tùy loại archive.

| Gói đầu vào | Phụ thuộc thường cần trên managed node | Điều cần kiểm tra |
| --- | --- | --- |
| `.tar` / `.tar.gz` / `.tar.xz` / `.tar.bz2` | GNU tar hoặc công cụ tar tương thích mà module yêu cầu | Có thể xử lý đúng loại nén và quyền tệp |
| `.zip` | `unzip` và công cụ lấy thông tin archive như `zipinfo` | Phần mềm có sẵn trên image tối giản hay không |
| `.tar.zst` | `zstd` và công cụ tar phù hợp | Phiên bản module và công cụ hỗ trợ zstd |
| `community.general.archive` với `format: zstd` | Thư viện Python `zstandard` trên host chạy module | Kiểm tra tương thích với phiên bản collection được dùng |

`community.general.archive` tạo archive bằng thư viện Python như `tarfile`, `zipfile` và các codec tương ứng. Các phiên bản mới có hỗ trợ `zstd`, nhưng phải kiểm tra điều kiện phiên bản và dependency trước khi chọn định dạng.

Ví dụ bước kiểm tra lệnh trên Linux:

```bash
command -v tar
command -v unzip
command -v zipinfo
command -v zstd
```

Các lệnh này chỉ là kiểm tra thủ công; một máy không cần đủ cả bốn công cụ nếu nó chỉ dùng một định dạng. Với image tối giản hoặc execution environment, hãy quản lý phụ thuộc một cách rõ ràng. Đừng giả định việc cài `community.general` đồng thời cài mọi công cụ hệ điều hành cần thiết cho `unarchive`.

## 7. Thực hành: đóng gói và giải nén trên `localhost`

Bài thực hành sử dụng một cây thư mục ở `/tmp/ansible-archive-learning` trên **Linux/macOS**, có Python, Ansible và collection `community.general` tương thích. Chỉ chạy trên môi trường thực hành; bảo đảm đường dẫn này không chứa dữ liệu bạn cần giữ.

Các bước:

1. Tạo hai file văn bản trong thư mục nguồn.
2. Dùng `community.general.archive` tạo file `.tar.gz` ở thư mục gói riêng.
3. Xác nhận file archive có tồn tại và kích thước lớn hơn 0.
4. Dùng `ansible.builtin.unarchive` giải nén vào thư mục đích đã có sẵn.
5. Dùng `ansible.builtin.find` kiểm tra các file được khôi phục và xem kết quả của từng module.

### 7.1. Chuẩn bị

Nếu đã có `ansible-core`, cài collection theo phiên bản phù hợp:

```bash
ansible-galaxy collection install community.general
ansible-doc -t module community.general.archive
ansible-doc -t module ansible.builtin.unarchive
```

Tạo file `archive-demo.yml` như sau.

### 7.2. Playbook hoàn chỉnh

```yaml
---
- name: Practice archiving and extracting on localhost
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    root_dir: /tmp/ansible-archive-learning
    source_dir: /tmp/ansible-archive-learning/source
    package_dir: /tmp/ansible-archive-learning/packages
    restore_dir: /tmp/ansible-archive-learning/restored
    archive_file: /tmp/ansible-archive-learning/packages/demo.tar.gz

  tasks:
    - name: Prepare directories for the exercise
      ansible.builtin.file:
        path: "{{ item }}"
        state: directory
        mode: "0755"
      loop:
        - "{{ source_dir }}"
        - "{{ package_dir }}"
        - "{{ restore_dir }}"

    - name: Create a sample configuration file
      ansible.builtin.copy:
        dest: "{{ source_dir }}/app.conf"
        content: |
          server_name=demo
          listen_port=8080
        mode: "0644"

    - name: Create another sample text file
      ansible.builtin.copy:
        dest: "{{ source_dir }}/README.txt"
        content: |
          This directory is a safe Ansible archive demonstration.
        mode: "0644"

    - name: Create a compressed archive on this host
      community.general.archive:
        path: "{{ source_dir }}"
        dest: "{{ archive_file }}"
        format: gz
        mode: "0640"
        remove: false
      register: archive_result

    - name: Check the generated archive file
      ansible.builtin.stat:
        path: "{{ archive_file }}"
      register: package_stat

    - name: Ensure the generated archive is not empty
      ansible.builtin.assert:
        that:
          - "package_stat.stat.exists"
          - "package_stat.stat.isreg"
          - "package_stat.stat.size > 0"
        fail_msg: "The archive file is missing or empty."

    - name: Extract an archive already on localhost
      ansible.builtin.unarchive:
        src: "{{ archive_file }}"
        dest: "{{ restore_dir }}"
        remote_src: true
        list_files: true
      register: extract_result

    - name: Find restored sample files recursively
      ansible.builtin.find:
        paths: "{{ restore_dir }}"
        patterns:
          - app.conf
          - README.txt
        file_type: file
        recurse: true
      register: restored_files

    - name: Ensure both sample files are present
      ansible.builtin.assert:
        that:
          - "restored_files.matched == 2"
        fail_msg: "Expected to find app.conf and README.txt after extraction."

    - name: Print the resulting archive and extraction details
      ansible.builtin.debug:
        msg:
          - "archive={{ archive_file }}"
          - "source_changed={{ archive_result.changed }}"
          - "extract_changed={{ extract_result.changed }}"
          - "restored_count={{ restored_files.matched }}"
          - "archive_members={{ extract_result.files | default([]) }}"
```

Vì `community.general.archive` có thể lưu đường dẫn thư mục gốc trong cấu trúc archive, bài tập dùng `find: recurse: true` để tìm file thay vì giả định mọi gói đều giải nén trực tiếp hai file vào ngay tầng đầu tiên của `restore_dir`. Đọc `extract_result.files` để thấy tên thành viên mà module trả về.

### 7.3. Kiểm tra trước khi áp dụng

```bash
ansible-playbook -i 'localhost,' archive-demo.yml --syntax-check
ansible-playbook -i 'localhost,' archive-demo.yml --list-hosts
ansible-playbook -i 'localhost,' archive-demo.yml --check --diff
```

`--syntax-check` xác nhận cấu trúc cơ bản của playbook; nó không thay thế kiểm tra quyền đọc, công cụ giải nén hay nội dung archive. `--check --diff` dùng để xem trước thay đổi **ở những module hỗ trợ**.

Đặc biệt, `ansible.builtin.unarchive` chỉ hỗ trợ check mode **một phần**; với gói tar nén gzip, dự đoán thay đổi có giới hạn và task có thể bị bỏ qua. Các task đọc kết quả phụ thuộc file vừa tạo cũng có thể thất bại hoặc không có dữ liệu trong check mode trên môi trường mới. Vì vậy, **không nên yêu cầu toàn bộ playbook bài tập phải PASS trong check mode** nếu file archive và thư mục đích còn chưa được tạo.

### 7.4. Chạy thật và quan sát kết quả

```bash
ansible-playbook -i 'localhost,' archive-demo.yml
```

Khi chạy lần đầu, Ansible tạo hai file nguồn, archive và giải nén vào thư mục khôi phục. Nếu phụ thuộc đầy đủ, task cuối hiển thị đường dẫn archive, các cờ `changed` và số file kiểm tra được.

Chạy lại:

```bash
ansible-playbook -i 'localhost,' archive-demo.yml
```

Quan sát `changed` ở từng module. Module `file` và `copy` thường báo `ok` khi trạng thái đã đúng; còn hành vi archive/unarchive tùy nội dung, metadata, khả năng so sánh và phiên bản module. **Không bắt buộc toàn bộ quá trình phải có `changed=0` để khẳng định cú pháp đúng**. Khi dùng production, cần thêm tiêu chí phát hành, checksum và chiến lược idempotency theo phiên bản.

### 7.5. Xem cấu trúc gói nén bằng tiện ích hệ điều hành

Trên máy thực hành có GNU tar, có thể kiểm tra gói mà không giải nén:

```bash
tar -tzf /tmp/ansible-archive-learning/packages/demo.tar.gz
```

Đầu ra sẽ cho biết tên các thành viên nằm trong archive và mức thư mục được bảo toàn. Đây là bước hữu ích khi cần viết `creates` hoặc xác nhận đường dẫn sau khôi phục. Tệp archive trong bài được tạo từ hai file đã biết, giúp thực hành an toàn hơn việc giải nén một gói tải từ nguồn chưa được kiểm chứng.

## 8. Kết hợp với `fetch` để lưu archive tập trung

Một trường hợp thường gặp: mỗi server tạo gói log/config của chính nó, nhưng đội vận hành muốn lưu về control node.

```yaml
- name: Archive configuration on each server
  community.general.archive:
    path: /etc/example-app
    dest: /var/tmp/example-app-config.tar.gz
    format: gz
    mode: "0640"
  become: true

- name: Fetch each archive to the controller
  ansible.builtin.fetch:
    src: /var/tmp/example-app-config.tar.gz
    dest: ./backups/
    flat: false
  become: true
```

Giả định các đường dẫn có thật, người chạy có quyền và `./backups/` là vị trí lưu được bảo vệ. Với `flat: false`, module `fetch` thông thường tách đường dẫn theo host trong cây đầu ra để tránh các máy ghi đè file của nhau. Không dùng một tên tệp duy nhất trên controller cho mọi host nếu chưa có cơ chế định danh.

Quy trình backup thực tế còn cần chính sách giữ phiên bản, mã hóa khi lưu/chuyển, hạn chế quyền đọc, checksum và **kiểm thử khôi phục**. Một archive được tạo không tự chứng minh rằng toàn bộ dữ liệu cần thiết đã được sao lưu hoặc có thể phục hồi.

## 9. Bảo vệ quyền tệp và nguồn archive

Gói nén có thể chứa file cấu hình, khóa riêng, token hoặc dữ liệu log nhạy cảm. Vì vậy, trước khi tạo hoặc giải nén, cần xác định rõ:

- Archive có chứa secret không? Nếu có, chọn vị trí lưu trữ, mã hóa và chính sách truy cập phù hợp; tránh đưa nội dung vào Git hoặc log.
- Ai sở hữu tệp archive và thư mục đích? Dùng `mode` dạng chuỗi, `owner`/`group` và `become` có mục đích.
- Archive đến từ nguồn nào? Ưu tiên artifact đã kiểm tra checksum/chữ ký và có kênh phát hành tin cậy.
- Danh sách thành viên có đường dẫn tuyệt đối, `..`, symlink hoặc liên kết tới vị trí nhạy cảm không? Cần kiểm tra nội dung trước khi giải nén gói chưa được tin cậy.
- Dung lượng gói và dung lượng sau giải nén có thể gây đầy đĩa không? Đừng chỉ kiểm tra kích thước file nén, vì archive có thể mở rộng rất lớn.

Đặc biệt, **không nên giải nén archive không tin cậy với quyền root** vào thư mục hệ thống. Việc giải nén có thể tạo hoặc ghi đè nhiều tệp, giữ lại metadata, symlink hay cấu trúc mà người vận hành không lường trước. Cần kiểm tra archive trước và chỉ dùng nguồn tin cậy.

Trong Ansible, việc đặt `become: true` làm thay đổi quyền của các thao tác trên managed node; nó không thay thế xác thực nguồn artifact. Nếu kho artifact yêu cầu mật khẩu/token, dùng Vault hoặc credential store và `no_log` ở những task phù hợp, tránh truyền secret qua URL hoặc debug.

## 10. Đọc kết quả và chẩn đoán lỗi thường gặp

| Lỗi / hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `couldn't resolve module/action 'community.general.archive'` | Chưa cài `community.general`, sai phiên bản hoặc runtime đang dùng sai collection path | Kiểm tra `ansible-galaxy collection list`, `ansible-doc` và EE đang chạy |
| `unarchive` hoạt động nhưng `archive` không chạy | `unarchive` thuộc core, `archive` thuộc collection khác | Cài collection tương thích, dùng FQCN |
| `archive` báo không tạo được `dest` | Thư mục cha chưa tồn tại, thiếu quyền ghi hoặc đường dẫn sai | Tạo thư mục bằng `file` trước; kiểm tra `become`/quyền |
| `unarchive` không tìm thấy `src` | Nhầm nguồn ở controller và trên managed node | Dùng `remote_src` đúng bối cảnh; kiểm tra file bằng `stat` |
| `unarchive` báo thư mục `dest` không tồn tại | Module không tự tạo thư mục nền | Tạo `dest` bằng `ansible.builtin.file` trước |
| Module từ chối file `.gz` một tệp | File đã nén nhưng không chứa archive | Tạo tar.gz thật với `force_archive: true`, hoặc dùng công cụ giải nén phù hợp |
| Không giải nén được `.zip` | Thiếu `unzip`/`zipinfo` hoặc gói không hợp lệ | Kiểm tra công cụ trên host đích và cấu trúc archive |
| Không xử lý được `.tar.zst` | Thiếu `zstd`, Python dependency hoặc phiên bản không hỗ trợ | Kiểm tra công cụ trên nơi giải nén, thư viện khi tạo và version collection |
| `--check` không dự đoán được kết quả giải nén | `unarchive` chỉ hỗ trợ check mode một phần | Xem tài liệu module; thử trên môi trường cô lập trước khi rollout |
| `creates` làm task luôn `skipped` dù archive đã đổi | Đường dẫn marker đã tồn tại | Dùng đường dẫn release phiên bản mới hoặc chiến lược kiểm tra khác |
| File không xuất hiện ngay ở tầng đầu của `dest` | Archive chứa thư mục gốc hoặc cấu trúc lồng nhau | Xem danh sách thành viên, tìm đệ quy, điều chỉnh cấu trúc gói |
| Gói tạo được nhưng controller không thấy | `archive` tạo file trên host thực thi | Dùng `fetch` hoặc thiết kế nơi lưu trữ artifact |
| File archive có checksum khác dù dữ liệu nguồn giống | Metadata/thứ tự mục archive không ổn định | Chuẩn hóa quy trình tạo gói nếu cần artifact tái lập |
| Archive chứa tệp bị ghi đè ngoài dự kiến | Nội dung gói, đường dẫn giải nén hoặc quyền quá rộng | Kiểm tra thành viên trước khi giải nén; dùng thư mục release riêng |

Một quy trình điều tra hợp lý:

1. **Xác định nơi module chạy:** control node, managed node hay host được `delegate_to`.
2. **Xác nhận FQCN và collection:** `ansible-doc`, `ansible-galaxy collection list` trong cùng môi trường chạy.
3. **Xác nhận nguồn và đích:** `stat` kiểm tra file nguồn, `file` tạo thư mục cha/thư mục đích, xem quyền.
4. **Kiểm tra cấu trúc archive:** phân biệt tar/zip và file nén đơn, liệt kê nội dung bằng công cụ phù hợp.
5. **Kiểm tra chương trình phụ thuộc và metadata:** tar/unzip/zipinfo/zstd, Python, owner/group/mode.
6. **Thử khôi phục trong thư mục cô lập:** xem output từng task, rồi mới áp dụng lên nhóm production.

Khi cần log chi tiết, có thể dùng `-vvv` để xem chẩn đoán. Không in secret hoặc thông tin nội bộ nhạy cảm ra log chia sẻ chung.

## 11. Thiết kế quản lý gói nén cho nhiều máy nhất quán

Một quy trình phát hành hạ tầng có thể dùng cả việc tạo và giải nén archive, nhưng nên phân biệt ba giai đoạn:

| Giai đoạn | Hoạt động | Kiểm tra quan trọng |
| --- | --- | --- |
| **Build/package** | Tạo archive từ nguồn đã duyệt | Phiên bản collection, danh sách nội dung, quyền, checksum |
| **Distribute** | Đưa artifact tới từng host hoặc kho lưu trữ | Nguồn đáng tin cậy, integrity, credentials, băng thông |
| **Extract/activate** | Giải nén vào thư mục release rồi kích hoạt | Đường dẫn đích, phụ thuộc hệ thống, phiên bản, rollback, trạng thái dịch vụ |

Với nhiều host, nên:

- Lưu playbook, role, `requirements.yml` và cấu hình phát hành trong Git; pin phiên bản và sử dụng execution environment đã kiểm thử.
- Dùng tên gói và thư mục có phiên bản để mỗi lần triển khai có dấu vết rõ ràng; tránh `creates` trỏ mãi về một marker chung cho mọi bản phát hành.
- Kiểm tra inventory và host pattern trước khi chạy, sau đó dùng `--limit`/`serial` hoặc môi trường staging nếu cần phân đợt.
- Kiểm tra thay đổi trước với `--check --diff` trong phạm vi được module hỗ trợ, và thử khôi phục artifact thực tế trên môi trường cô lập.
- Tách giải nén khỏi việc kích hoạt dịch vụ: chỉ restart hoặc cập nhật symlink/current release sau khi kiểm tra nội dung và sức khỏe ứng dụng.
- Ghi nhận kết quả từng host trong `PLAY RECAP`; hiểu rằng archive/unarchive không phải giao dịch nguyên tử có rollback tự động.

Với môi trường nhiều nhóm, Ansible Automation Platform có thể quản lý credential, inventory, job template và lịch sử thực thi; phần playbook vẫn dựa trên cùng module và collection. Yếu tố quan trọng là **runtime/collection và phụ thuộc hệ điều hành của nơi chạy job phải phù hợp với artifact**.

## 12. Bài tập và câu hỏi tự kiểm tra

### Bài tập 1: chọn đúng module

Ghép tình huống với lựa chọn phù hợp:

| Yêu cầu | Cách giải quyết |
| --- | --- |
| Nén `/etc/example-app` trên từng Linux server | `community.general.archive` |
| Giải nén file ZIP đã nằm trong `/tmp` của server | `ansible.builtin.unarchive` với `remote_src: true` |
| Giải nén `files/app.tar.gz` từ controller sang server | `ansible.builtin.unarchive` với `remote_src: false` |
| Tải file tar.gz từ kho artifact, kiểm tra hash rồi giải nén | `get_url` kèm `checksum` rồi `unarchive remote_src: true` |
| Chuyển archive được tạo trên mỗi host về controller | `ansible.builtin.fetch` |

### Bài tập 2: xác định lỗi cấu hình

Đọc đoạn sau:

```yaml
- name: Extract a remote package
  ansible.builtin.unarchive:
    src: /var/cache/app.tar.gz
    dest: /opt/example-app
```

Giả sử file gói chỉ tồn tại trên managed node. Hãy chỉ ra hai điều cần kiểm tra.

**Đáp án:** bổ sung `remote_src: true`; bảo đảm `/opt/example-app` đã tồn tại và có quyền ghi phù hợp. Cũng cần kiểm tra `app.tar.gz` thực sự là archive hợp lệ, có đủ công cụ giải nén.

### Bài tập 3: so sánh hai loại file

Xét hai file được tạo từ một file cấu hình duy nhất:

1. `config.ini.gz` tạo từ nén gzip thông thường.
2. `config.tar.gz` tạo với `force_archive: true`.

**Câu hỏi:** file nào có thể đưa trực tiếp vào `ansible.builtin.unarchive`?

**Đáp án:** file thứ hai nếu nội dung thực sự chứa tar archive. File `.gz` chỉ chứa luồng dữ liệu nén không phải định dạng archive.

### Bài tập 4: thực hành tính hội tụ

Chạy `archive-demo.yml` hai lần và so sánh `archive_result.changed`, `extract_result.changed` và `restored_files.matched`. Giải thích vì sao gói nén có thể có metadata thay đổi dù hai file văn bản nguồn không đổi. Sau đó sửa nội dung `app.conf`, chạy lại và xem module nào báo thay đổi.

Nếu muốn thử `creates`, trước tiên liệt kê thành viên archive và chọn một đường dẫn **chính xác bên trong `restore_dir`** được tạo ra sau khi giải nén. Ghi nhận rằng marker đó sẽ khiến lần chạy sau có thể bỏ qua giải nén kể cả khi archive nguồn thay đổi.

### Câu hỏi ngắn

**1. Vì sao máy có `ansible-core` có thể chạy `unarchive` nhưng không chạy được `archive`?**  
Vì `ansible.builtin.unarchive` thuộc core, còn `community.general.archive` thuộc collection bổ sung.

**2. `community.general.archive` tự chuyển archive về controller không?**  
Không. Nó làm việc với nguồn và đích trên host thực thi; cần bước `fetch` hoặc chuyển artifact riêng.

**3. `remote_src: true` của `unarchive` có nghĩa gì?**  
Archive nguồn đã tồn tại trên managed node; Ansible không cần lấy nó từ controller theo cách mặc định.

**4. `creates` có kiểm tra nội dung archive mới nhất không?**  
Không. Nó chỉ dùng sự tồn tại của một đường dẫn dưới `dest` để quyết định bỏ qua.

**5. Vì sao `unarchive --check` đôi khi không báo thay đổi dự kiến cho `.tar.gz`?**  
Vì khả năng check mode của `unarchive` chỉ hỗ trợ một phần, đặc biệt bị giới hạn với tar gzip.

**6. Giải nén thành công có nghĩa là hệ thống đã phục hồi hoặc ứng dụng hoạt động đúng chưa?**  
Chưa. Cần kiểm tra file, quyền, cấu hình, tính toàn vẹn và trạng thái ứng dụng sau giải nén.

**7. Có nên bật `remove: true` khi mới tập dùng `archive` không?**  
Không. Nó xóa nguồn sau đóng gói; chỉ dùng trong quy trình đã được kiểm thử đầy đủ.

**8. Có nên giải nén một archive chưa được kiểm chứng với quyền root không?**  
Không. Cần xác minh nguồn, checksum và đường dẫn thành viên trước khi thực thi với quyền cao.

## Tài liệu chính thức

- [community.general.archive module — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/collections/community/general/archive_module.html): nguồn module, `path`, `dest`, `format`, `remove`, `force_archive` và khả năng check mode.
- [ansible.builtin.unarchive module — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/unarchive_module.html): `remote_src`, `creates`, `list_files`, định dạng hỗ trợ và giới hạn giải nén.
- [Using Ansible collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/index.html): tổ chức và sử dụng nội dung từ collections.
- [Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): `ansible-galaxy`, `requirements.yml` và quản lý phụ thuộc.
- [ansible.builtin.get_url module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/get_url_module.html): tải artifact và kiểm tra checksum.
- [ansible.builtin.fetch module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/fetch_module.html): chuyển file từ managed node về controller.
- [Using check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): dự đoán thay đổi và giới hạn check mode theo module.
