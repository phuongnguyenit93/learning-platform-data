# Đọc tệp từ máy đích bằng slurp hoặc fetch trong Ansible

## 1. Bài toán: thông tin nằm trên managed node

Trong quản trị hệ thống, không phải mọi dữ liệu đều có sẵn tại **control node**. File cấu hình đang hoạt động, log ứng dụng, báo cáo trạng thái, chứng chỉ công khai hoặc kết quả do chương trình tạo ra có thể nằm **trên managed node**. Để kiểm tra và lưu bằng chứng trước khi thay đổi hạ tầng, đôi khi cần lấy nội dung của những file đó về phía điều khiển.

Ansible có hai module tích hợp phục vụ nhu cầu này:

- **`ansible.builtin.slurp`:** đọc nội dung **một file trên managed node** và trả lại nội dung trong **biến kết quả của task**, mặc định được mã hóa Base64.
- **`ansible.builtin.fetch`:** lấy **một file từ managed node** rồi lưu thành **file trên control node** tại đường dẫn `dest`.

Đây là chủ đề thuộc chương **Tệp và mẫu** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Việc nắm rõ chiều truyền dữ liệu và đặc tính của hai module giúp dùng inventory, playbook, biến Jinja2, roles/collections và Vault đúng mục đích; đồng thời hỗ trợ kiểm tra trước thay đổi và lưu bằng chứng khi vận hành nhiều máy nhất quán.

Sau bài học, bạn sẽ có thể:

1. Phân biệt `slurp`, `fetch` và `copy` theo **chiều truyền dữ liệu** và **dạng kết quả**.
2. Dùng `register` và bộ lọc `b64decode` để đọc một **file văn bản** trong playbook.
3. Dùng `fetch` để thu thập file từ nhiều host mà không ghi đè lẫn nhau.
4. Xử lý file không tồn tại, quyền truy cập, kết quả đăng ký và dữ liệu nhạy cảm.
5. Chọn module dựa trên kích thước file, kiểu nội dung và mục đích lưu trữ; hiểu giới hạn của `--check` và việc kiểm tra checksum.

## 2. Dòng dữ liệu: đọc nội dung hay lưu bản sao?

```mermaid
flowchart TB
    subgraph Managed["Managed node"]
        File["/etc/os-release<br/>File đang tồn tại"]
    end
    subgraph Controller["Control node"]
        Result["Biến đăng ký<br/>remote_file.content"]
        Disk["File trên ổ đĩa<br/>collected/web01/etc/os-release"]
        Playbook["Playbook và biểu thức Jinja2"]
    end
    File -->|"slurp: nội dung Base64"| Result
    Result -->|"b64decode: xử lý văn bản"| Playbook
    File -->|"fetch: chuyển bản sao"| Disk
```

So sánh trực tiếp:

| Tiêu chí | `ansible.builtin.slurp` | `ansible.builtin.fetch` |
| --- | --- | --- |
| Đầu vào | `src`: đường dẫn **file ở managed node** | `src`: đường dẫn **file ở managed node**, `dest`: đường dẫn lưu phía control node |
| Đầu ra chính | Dictionary trong kết quả task, có `content` và `encoding` | File được lưu trên ổ đĩa control node |
| Dạng nội dung | Mặc định là chuỗi Base64 (cần giải mã nếu xử lý text) | Nội dung file được chuyển về để lưu nguyên bản |
| Trường hợp phù hợp | File nhỏ cần đọc, kiểm tra điều kiện hoặc phân tích ngay trong playbook | Thu thập chứng cứ, cấu hình, báo cáo hoặc file nhị phân |
| Nhiều host | Kết quả `register` gắn với từng host | Mặc định tổ chức file theo tên inventory host và đường dẫn nguồn |
| Rủi ro chính | Tốn RAM và làm lộ nội dung khi log biến | Lưu bản sao nhạy cảm trên controller; va chạm tên nếu cấu hình `flat` sai |
| Đọc thư mục đệ quy | Không | Không |

**Không có module nào trong hai module này tự động thay đổi file nguồn** trên managed node. Tuy nhiên, `fetch` **có thể ghi hoặc ghi đè** file đích trên control node khi nội dung khác; vì vậy không nên coi nó là thao tác “chỉ đọc ở mọi phía”.

### Phân biệt với các công cụ hay bị nhầm

| Module/cơ chế | Chiều thao tác | Mục đích |
| --- | --- | --- |
| `ansible.builtin.copy` | Thông thường control node → managed node | Đưa file hoặc nội dung đến máy đích |
| `ansible.builtin.template` | Render Jinja2 trên control node → managed node | Tạo file cấu hình theo biến từng host |
| `ansible.builtin.slurp` | Managed node → biến kết quả trên control node | Đọc nội dung file trong luồng task |
| `ansible.builtin.fetch` | Managed node → file trên control node | Thu thập và lưu bản sao file |
| `lookup('ansible.builtin.file', '...')` | Đọc file **đang nằm trên control node** | Đọc tài nguyên cục bộ để dùng trong biểu thức |

`copy` có tùy chọn `remote_src` để lấy nguồn từ máy đích trong một số trường hợp; điều đó **không biến `copy` thành `fetch`**. Cần xác định rõ *file nguồn ở đâu* và *file đích cần nằm ở đâu* trước khi chọn module.

## 3. Đọc tệp bằng ansible.builtin.slurp

### 3.1. Cú pháp cơ bản

```yaml
- name: Đọc nội dung /etc/os-release từ managed node
  ansible.builtin.slurp:
    src: /etc/os-release
  register: os_release_raw
```

Đây là một **task** nằm trong `tasks` của một play. Khi thực thi, Ansible đọc file trên **host đích hiện tại** và lưu kết quả vào biến `os_release_raw` của host đó. Tùy phiên bản và tùy chọn, dữ liệu trả về có thể trông như sau:

```yaml
os_release_raw:
  changed: false
  content: "TkFNRT0iRXhhbXBsZSBMaW51eCIK"
  encoding: base64
  source: /etc/os-release
```

Nội dung Base64 trong ví dụ chỉ là một giá trị minh họa, không đại diện cho hệ điều hành thật.

Ba trường quan trọng:

- `content`: nội dung file đã đọc, **mặc định được mã hóa Base64**.
- `encoding`: mô tả cách nội dung được biểu diễn, thông thường là `base64`.
- `source`: đường dẫn file trên managed node được đọc.

Trong các phiên bản có hỗ trợ `armor` (từ `ansible-core 2.21`), mặc định `armor: true` giữ kết quả Base64. Tùy chọn `armor: false` có thể trả nội dung dạng văn bản UTF-8; không nên dùng nó theo thói quen với file nhị phân hoặc nội dung không chắc encoding, và cần kiểm tra phiên bản đang vận hành. Các ví dụ chính của bài **giữ hành vi Base64 mặc định** để có tính tương thích rộng.

### 3.2. Giải mã Base64 khi cần xử lý text

Để đọc văn bản từ `content`, dùng bộ lọc Jinja2 `b64decode`:

```yaml
- name: Hiển thị số dòng của file os-release
  ansible.builtin.debug:
    msg: >-
      Host {{ inventory_hostname }}:
      {{ (os_release_raw.content | b64decode).splitlines() | length }} dòng
```

`b64decode` nhận chuỗi Base64 và trả về **chuỗi văn bản**. Ví dụ nếu file chứa:

```text
NAME="Example Linux"
ID=example
```

thì biểu thức `os_release_raw.content | b64decode` có kết quả là nội dung văn bản trên. Dùng `splitlines()` nếu muốn đếm dòng hoặc dùng các bộ lọc Jinja2 phù hợp để xử lý văn bản đã nhận.

**Không nên in nguyên kết quả `debug: var=os_release_raw` trong môi trường sản xuất.** Đó có thể là một bản sao Base64 của file nhạy cảm. Base64 là **mã hóa biểu diễn**, **không phải mã hóa bảo mật**; người có quyền xem log hoàn toàn có thể giải mã.

### 3.3. Nội dung nhiều dòng và encoding

Một số file có mã hóa ký tự không phải UTF-8. Bộ lọc `b64decode` mặc định dùng UTF-8 nhưng hỗ trợ chỉ định encoding khi đã biết định dạng, ví dụ:

```yaml
msg: "{{ encoded_text | b64decode(encoding='utf-16-le') }}"
```

Đoạn trên giả định `encoded_text` là Base64 của dữ liệu UTF-16 little-endian. Chọn sai encoding có thể làm hỏng hoặc không đọc được văn bản. Nếu mục tiêu là **sao lưu chính xác byte nhị phân** (file nén, ảnh, chứng chỉ dạng binary), dùng `fetch` thay vì giải mã Base64 thành một chuỗi rồi cố ghi ra file bằng `copy.content`; việc chuyển bytes sang string có thể làm mất dữ liệu.

### 3.4. Giới hạn bộ nhớ và kích thước file

`slurp` giữ dữ liệu **trong bộ nhớ** dưới dạng Base64, làm tăng lượng dữ liệu cần truyền và xử lý. Tài liệu Ansible cảnh báo cần tính tới ít nhất **gấp đôi dung lượng RAM so với kích thước file gốc** cho thao tác này; mức dùng thực tế còn phụ thuộc cách triển khai, số host và số task cùng thực thi.

Với các file nhỏ như `/etc/os-release`, file PID hoặc cấu hình text vài KB, `slurp` thuận tiện. Với log vài GB, ảnh máy ảo, gói backup hoặc file nhị phân lớn, `slurp` thường là lựa chọn không phù hợp.

## 4. Thu thập file bằng ansible.builtin.fetch

`fetch` hoạt động tương tự `copy` nhưng **theo chiều ngược lại**: file nguồn nằm trên managed node, bản sao được lưu trên control node.

### 4.1. Cú pháp cơ bản

```yaml
- name: Thu thập file os-release của máy đích
  ansible.builtin.fetch:
    src: /etc/os-release
    dest: ./collected/
```

Các tham số quan trọng:

| Tham số | Bắt buộc | Vai trò |
| --- | :---: | --- |
| `src` | Có | Đường dẫn **file** ở managed node; không nhận thư mục |
| `dest` | Có | Đường dẫn lưu phía **control node** |
| `flat` | Không | Mặc định `false`: giữ cây thư mục theo tên host và đường dẫn file nguồn |
| `validate_checksum` | Không | Mặc định `true`: kiểm tra checksum file nguồn và file đích sau khi truyền |
| `fail_on_missing` | Không | Mặc định `true`: task thất bại nếu không đọc được file nguồn |

Nếu file đã được thu thập trước đó mà nội dung khác với file nguồn, `fetch` có thể **ghi đè file đích** bằng bản mới. `validate_checksum` là kiểm tra tính toàn vẹn khi truyền, **không thay cho chữ ký số, cơ chế lưu trữ bất biến hoặc hệ thống backup có versioning**.

### 4.2. Đường dẫn lưu mặc định khi có nhiều host

Giả sử inventory có `web01` và `web02`, cả hai cùng chứa `/etc/os-release`. Task:

```yaml
- name: Lấy os-release theo từng host mà không đè lẫn nhau
  ansible.builtin.fetch:
    src: /etc/os-release
    dest: ./collected/
    flat: false
```

Ví dụ cấu trúc file **sau khi fetch thành công** (giả sử đường dẫn `./collected` được resolve trong thư mục dự án đang chạy):

```text
collected/
├── web01/
│   └── etc/
│       └── os-release
└── web02/
    └── etc/
        └── os-release
```

Tên thư mục host được suy ra từ **inventory hostname**, không nhất thiết bằng `ansible_host`, IP hoặc hostname của hệ điều hành. Nếu inventory có alias `web01` với `ansible_host: 192.0.2.11`, thư mục được đặt theo `web01`.

Tổ chức này giúp giữ một bản của mỗi host ngay cả khi nhiều máy có file cùng tên. Nó phù hợp cho việc thu thập cấu hình, điều tra trạng thái trước và sau triển khai, hoặc xây một bộ chứng cứ theo host.

### 4.3. flat: true — gọn hơn nhưng dễ ghi đè

Khi đặt `flat: true`, `fetch` không tự thêm cây thư mục hostname + đường dẫn nguồn. Nếu `dest` kết thúc bằng dấu `/`, tên file cuối dùng **basename của `src`**:

```yaml
- name: Lấy bản sao vào thư mục phẳng
  ansible.builtin.fetch:
    src: /etc/os-release
    dest: ./flat/
    flat: true
```

Với cả `web01` và `web02`, hai task có thể cùng ghi `./flat/os-release`. File của host chạy sau có thể ghi đè file trước; trong chạy song song, kết quả càng khó dự đoán. **Không dùng cấu hình này khi thu thập cùng tên file từ nhiều host.**

Cách giữ tên host rõ ràng:

```yaml
- name: Thu thập file theo thư mục riêng của host
  ansible.builtin.fetch:
    src: /etc/os-release
    dest: "./flat/{{ inventory_hostname }}/"
    flat: true
```

Kết quả:

```text
flat/
├── web01/
│   └── os-release
└── web02/
    └── os-release
```

Nếu `flat: true` và `dest` không kết thúc bằng `/`, `dest` có thể được coi là **đường dẫn tên file đích**. Khi dùng trong pipeline, hãy quy ước rõ dấu `/`, tên host và thư mục lưu để tránh nhầm file với folder. Đừng dùng một `dest` có giá trị cố định cho mọi host khi nội dung có thể khác nhau.

## 5. Ví dụ thực hành tự chứa: đọc và thu thập cùng một file

Ta sẽ dùng `/etc/os-release` — file văn bản thường có trên các bản Linux hiện đại — để thực hành cả hai module mà **không can thiệp nội dung file gốc**.

### 5.1. Cấu trúc dự án

```text
ansible-file-lab/
├── inventory.ini
├── inspect-files.yml
└── collected/         # Được tạo khi fetch lưu file
```

File `inventory.ini`:

```ini
[linux]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy
```

Hai địa chỉ `192.0.2.x` thuộc dải IP dùng cho tài liệu. Khi muốn chạy thật, thay bằng Linux hosts đã cấp quyền và có cơ chế SSH phù hợp; file `/etc/os-release` phải tồn tại và có thể đọc bởi tài khoản kết nối.

### 5.2. Playbook inspect-files.yml

```yaml
---
- name: Đọc và lưu dấu vết hệ điều hành của managed nodes
  hosts: linux
  gather_facts: false

  tasks:
    - name: Kiểm tra file os-release là file thông thường
      ansible.builtin.stat:
        path: /etc/os-release
        follow: true
      register: os_release_stat

    - name: Bảo đảm file os-release tồn tại trước khi đọc
      ansible.builtin.assert:
        that:
          - os_release_stat.stat.exists | default(false)
          - os_release_stat.stat.isreg | default(false)
        fail_msg: "/etc/os-release không tồn tại hoặc không phải file thường"

    - name: Đọc nội dung file os-release vào biến
      ansible.builtin.slurp:
        src: /etc/os-release
      register: os_release_raw

    - name: Chỉ hiển thị số dòng đã đọc, không in toàn bộ file
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          {{ (os_release_raw.content | b64decode).splitlines() | length }} dòng

    - name: Thu thập bản sao file os-release về control node
      ansible.builtin.fetch:
        src: /etc/os-release
        dest: ./collected/
        flat: false
        validate_checksum: true
      register: os_release_fetch

    - name: Ghi nhận đã xử lý file của host
      ansible.builtin.debug:
        msg: "Đã thu thập os-release từ {{ inventory_hostname }}"
```

**Điểm đáng chú ý trong ví dụ:**

1. `stat` kiểm tra file có tồn tại và là file thường. `follow: true` hữu ích vì trên một số Linux, `/etc/os-release` có thể là symlink; khi đó cần kiểm tra đối tượng đích của symlink.
2. `assert` khiến host báo lỗi rõ ràng nếu file không phù hợp. Nếu file có thật nhưng không đủ quyền đọc, `slurp` hoặc `fetch` vẫn có thể thất bại ở bước sau; `stat` không bảo đảm quyền đọc.
3. `slurp` trả nội dung dưới dạng Base64; biểu thức giải mã dùng để **đếm dòng**, không công bố dữ liệu toàn file.
4. `fetch` lưu bản sao file từ mỗi host vào cây thư mục riêng trên control node, không yêu cầu `become` trong tình huống file đọc công khai.
5. `register: os_release_fetch` giữ kết quả task fetch để dùng khi cần, nhưng **bản sao file thật nằm ở ổ đĩa**, không nằm trong `os_release_fetch.content` như với slurp.

Chạy các bước:

```bash
# Kiểm tra cú pháp trước khi làm việc với host
ansible-playbook -i inventory.ini inspect-files.yml --syntax-check

# Xác nhận tập host
ansible-playbook -i inventory.ini inspect-files.yml --list-hosts

# Thực hiện với một managed node đã được cấp quyền
ansible-playbook -i inventory.ini inspect-files.yml --limit web01

# Sau khi đã xác minh trên một máy, xử lý tập host dự kiến
ansible-playbook -i inventory.ini inspect-files.yml
```

Nếu thành công, kiểm tra nội dung ở `collected/web01/etc/os-release` và `collected/web02/etc/os-release` trên control node. Với nhiều môi trường hoặc CI, xác nhận trước đường dẫn làm việc thực tế và nơi lưu artifacts; đường dẫn tương đối không phải một vị trí tuyệt đối bất biến.

### Nếu chỉ cần xử lý dữ liệu và không cần lưu file

Bỏ task `fetch` và giữ `slurp`. Ví dụ, với một file YAML cấu hình **nhỏ, có nguồn tin cậy và được phép đọc**, có thể kết hợp các filter:

```yaml
- name: Đọc file YAML cấu hình ứng dụng từ managed node
  ansible.builtin.slurp:
    src: /etc/myapp/app.yml
  register: app_config_raw
  no_log: true

- name: Kiểm tra giá trị cấu hình mong muốn
  ansible.builtin.assert:
    that:
      - (app_config_raw.content | b64decode | from_yaml).deployment_mode == 'safe'
    fail_msg: "deployment_mode không đạt chính sách"
  no_log: true
```

Đây là trích đoạn phụ thuộc vào **file `/etc/myapp/app.yml` có thật** và schema có khóa `deployment_mode`. Nếu file thiếu, sai YAML hoặc khóa không tồn tại, Ansible có thể báo lỗi. Trong hệ thống thật nên tách bước kiểm tra file/schema thành các task rõ ràng. `no_log: true` giúp hạn chế lộ dữ liệu trong output của hai task, nhưng không thay thế quản trị secrets và quyền truy cập.

## 6. Khi file không tồn tại hoặc không đọc được

Không nên mặc định mọi host đều chứa file cùng tên. Cách xử lý phụ thuộc chính sách nghiệp vụ.

### 6.1. File là bắt buộc

Với file bắt buộc, nên **thất bại rõ ràng**, thay vì bỏ qua làm báo cáo có vẻ thành công:

```yaml
- name: Kiểm tra file audit bắt buộc có tồn tại
  ansible.builtin.stat:
    path: /var/log/myapp/audit.log
  register: audit_log_stat

- name: Dừng trên host chưa có file audit bắt buộc
  ansible.builtin.assert:
    that:
      - audit_log_stat.stat.exists | default(false)
      - audit_log_stat.stat.isreg | default(false)
    fail_msg: "Thiếu file audit bắt buộc"

- name: Thu thập file audit bắt buộc
  ansible.builtin.fetch:
    src: /var/log/myapp/audit.log
    dest: "./evidence/{{ inventory_hostname }}/"
    flat: true
```

`fetch` có `fail_on_missing: true` theo mặc định, nghĩa là file không thể đọc được vì thiếu file hoặc lý do khác khiến task thất bại. Tuy vậy, `assert` trước đó cho thông điệp phù hợp hơn cho trường hợp file thiếu. Nếu file quá lớn hoặc bị thay đổi trong lúc đọc, còn cần cân nhắc hiệu năng và tính nhất quán của dữ liệu thu thập.

### 6.2. File thực sự là tùy chọn

Nếu một số host chưa cài ứng dụng, file báo cáo có thể không tồn tại một cách hợp lệ:

```yaml
- name: Kiểm tra file trạng thái tùy chọn
  ansible.builtin.stat:
    path: /var/log/myapp/status.txt
  register: optional_status_stat

- name: Thu thập file trạng thái nếu hiện hữu
  ansible.builtin.fetch:
    src: /var/log/myapp/status.txt
    dest: "./status/{{ inventory_hostname }}/"
    flat: true
  when:
    - optional_status_stat.stat.exists | default(false)
    - optional_status_stat.stat.isreg | default(false)

- name: Thông báo khi host không có file trạng thái
  ansible.builtin.debug:
    msg: "Không có file trạng thái tùy chọn trên {{ inventory_hostname }}"
  when: not (optional_status_stat.stat.exists | default(false))
```

Khi task fetch bị `when` bỏ qua, **không có file mới được tạo bởi task đó**. Nhưng file cũ của những lần thu thập trước **có thể vẫn tồn tại** trong thư mục đích. Vì vậy, không nên coi “trên ổ đĩa có file backup” là bằng chứng rằng host có file nguồn tại lần chạy hiện tại; cần có chính sách làm sạch, timestamp hoặc manifest theo mỗi lần thu thập.

Một lựa chọn khác là `fail_on_missing: false`, nhưng tùy chọn này có thể làm bạn không nhận diện được việc **không đủ quyền đọc**. Chỉ dùng khi yêu cầu nghiệp vụ cho phép thiếu dữ liệu và có cơ chế giám sát rõ ràng.

## 7. Quyền truy cập, become và tác động tới hiệu năng

Đối với file chỉ root đọc được, việc dùng `become: true` có thể cần thiết:

```yaml
- name: Đọc file giới hạn quyền truy cập cho một kiểm tra nội bộ
  ansible.builtin.slurp:
    src: /etc/myapp/private-settings.conf
  register: private_settings
  become: true
  no_log: true
```

Đây chỉ là ví dụ chính sách truy cập; **không** in `private_settings.content` trong task tiếp theo. Lệnh cần quyền sudo hợp lệ và sự cho phép của chủ hệ thống.

Với `fetch`, tài liệu Ansible lưu ý: nếu dùng **`become`**, cơ chế fetch có thể gọi thêm **`slurp` để lấy nội dung phục vụ tính checksum**. Điều này có thể gần như làm **gấp đôi dữ liệu truyền**, đồng thời làm tăng mức dùng RAM ở máy đích hoặc control node, đặc biệt nguy hiểm với file lớn.

**Hướng xử lý:**

- Ưu tiên đọc bằng tài khoản có quyền thích hợp **mà không cần become** khi chính sách bảo mật cho phép.
- Không mở rộng quyền đọc nhạy cảm một cách tùy tiện chỉ để làm cho fetch chạy.
- Cân nhắc kích thước file và số host cùng chạy; giảm `forks` hoặc dùng `serial` để giới hạn mức đồng thời nếu cần.
- Với file cực lớn hoặc cần snapshot nhất quán, dùng quy trình backup được thiết kế riêng và lưu trữ bảo mật thay vì dựa hoàn toàn vào một task `slurp`/`fetch`.

Việc dùng `become` không tự mã hóa file đầu ra tại control node. Một file được phép đọc bằng root trên managed node có thể trở thành bản sao chứa bí mật trên ổ đĩa controller; cần áp dụng nguyên tắc quyền tối thiểu cho nơi lưu.

## 8. Checksum, check mode và idempotency

`fetch` có cơ chế kiểm tra checksum khi truyền (theo `validate_checksum: true`). Nếu file đích đã có và nội dung không thay đổi, Ansible có thể không cần ghi lại; nếu file nguồn thay đổi, file đích có thể được cập nhật. Đây là hành vi thuận tiện cho đồng bộ file đơn, **không phải cơ chế lưu lịch sử nhiều phiên bản**.

`slurp` chỉ đọc dữ liệu và thông thường báo `changed: false`. `fetch` có thể báo thay đổi ở **file cục bộ trên control node** khi lưu bản mới. Vì vậy:

| Trường hợp | Kết quả thực tế cần hiểu |
| --- | --- |
| `slurp` file text nhỏ | Nhận dữ liệu trong `register.content`; không tạo bản sao file đích |
| `fetch` lần đầu | Tạo bản sao file phía controller nếu có quyền ghi |
| `fetch` lần sau, nội dung không đổi | Thường không cần ghi đè nội dung |
| `fetch` lần sau, nội dung khác | Có thể cập nhật/ghi đè bản sao tại cùng `dest` |
| `fetch` trong `--check` | Hỗ trợ check mode nhưng chỉ nên dùng để đánh giá hành vi; không mặc định rằng file đã được lưu |
| `--diff` | Có thể thể hiện dữ liệu nhạy cảm hoặc thay đổi nội dung tùy module/callback; không dùng bừa bãi với secret |

Tài liệu hiện hành của hai module mô tả mức hỗ trợ `check_mode`; `slurp` không cung cấp diff nội dung, trong khi `fetch` có mức hỗ trợ diff riêng. Hãy đối chiếu `ansible-doc` của đúng phiên bản và thực hành trong môi trường được cấp quyền. Không xem một lần chạy `--check` thành công là bằng chứng đã thu thập được file làm artifacts.

Để phục vụ điều tra thay đổi theo thời gian, thay vì ghi đè một đường dẫn cố định, hãy thiết kế thư mục cho **mỗi phiên thu thập** (ví dụ build ID do CI cấp) hoặc lưu artifacts trong hệ thống có versioning và retention. Tránh chèn thời gian không ổn định vào biến khi mục tiêu là chạy idempotent trên cùng bộ snapshot.

## 9. Các lỗi phổ biến và cách khoanh vùng

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra hoặc sửa |
| --- | --- | --- |
| `slurp` trả chuỗi khó đọc | Nội dung đang ở Base64, không phải plain text | Với file văn bản, dùng `content \| b64decode` |
| `'dict object' has no attribute 'content'` | Dùng `register` từ `fetch` hoặc task bị skip/lỗi | Xác nhận module và trường trong kết quả; không mặc định fetch có `content` |
| `slurp` thiếu bộ nhớ khi đọc file lớn | Base64 và dữ liệu trong bộ nhớ làm tăng RAM | Ưu tiên `fetch` hoặc backup chuyên dụng; giới hạn đồng thời |
| `fetch` báo thiếu file/không thể đọc | `src` sai, file bị xóa, không đủ quyền hoặc filesystem thay đổi | `stat`, xác nhận quyền và chính sách `become` |
| `fetch` báo source là directory | Cả hai module yêu cầu **file**, không phải thư mục | Thu thập từng file hoặc dùng quy trình backup thư mục phù hợp |
| Hai host có file giống tên và bị ghi đè | Dùng `flat: true` và `dest` giống nhau | Dùng `flat: false` hoặc dest riêng theo `inventory_hostname` |
| File có trên control node nhưng không được cập nhật | Task fetch bị skip hoặc lỗi, bản sao cũ vẫn còn | Kiểm tra kết quả lần chạy, timestamp/manifest và chính sách xóa artifacts cũ |
| Tệp nhị phân đọc lại bị hỏng | Dùng `b64decode` tạo chuỗi rồi ghi như văn bản | Dùng `fetch` để bảo toàn bytes khi sao lưu binary |
| Fetch với `become` tốn nhiều băng thông/RAM | Cơ chế checksum có thể đọc qua `slurp` thêm lần nữa | Tránh become nếu có thể; giảm song song và chọn phương án thu thập phù hợp |
| File nội bộ hoặc secret bị lộ | `debug` in Base64, `--diff`/CI lưu nội dung hoặc file đích không bảo vệ | Không in secret, dùng `no_log` và phân quyền nơi lưu trên controller |
| Đường dẫn dest không như kỳ vọng | Nhầm `flat`, dấu `/`, working directory hoặc tên alias | Kiểm tra `--list-hosts`, chọn đường dẫn tuyệt đối hoặc thiết kế thư mục rõ ràng |

### Trình tự debug nên dùng

1. **Nguồn:** file có thật trên managed node hay không?
2. **Định dạng:** đó là file thường, symlink, thư mục hay một đối tượng đặc biệt?
3. **Quyền:** tài khoản kết nối có đủ quyền đọc không? Có cần `become` và đã được cấp phép chưa?
4. **Mục tiêu:** cần **xem nội dung trong biến** hay **lưu file trên controller**?
5. **Dung lượng:** kích thước file và số host xử lý đồng thời có phù hợp RAM/băng thông không?
6. **Đường dẫn đích:** `fetch` có tạo đúng cây thư mục theo host, hay nhiều host đang ghi cùng một tên file?
7. **An toàn:** nội dung file, kết quả `register` và artifacts có đang được lưu/chia sẻ đúng chính sách không?

## 10. Kết hợp với inventory, playbook và quy trình vận hành

Với nhiều host, pattern `hosts: web`, `hosts: database` hoặc `--limit web_prod` giúp giới hạn phạm vi lấy dữ liệu. Trước khi thu thập, nên xác nhận tập host bằng:

```bash
ansible-playbook -i inventory.ini inspect-files.yml --list-hosts
ansible-playbook -i inventory.ini inspect-files.yml --syntax-check
```

Khi cần đọc config theo môi trường, có thể để đường dẫn nguồn trong biến inventory hoặc `group_vars`:

```yaml
- name: Thu thập file cấu hình ứng dụng của host
  ansible.builtin.fetch:
    src: "{{ app_config_path }}"
    dest: "./evidence/{{ inventory_hostname }}/"
    flat: true
  when: app_config_path is defined
```

Đoạn trên giả định `app_config_path` là **đường dẫn file nguồn đã được kiểm soát** của host và có quyền đọc. Không cho dữ liệu đầu vào không tin cậy tự quyết định đường dẫn file nhạy cảm để thu thập. Với chứng cứ kiểm toán, cần theo dõi **ai đã thu thập, từ host nào, ở lần chạy nào, checksum nào và phạm vi quyền nào**. Bản sao trên control node không có nghĩa là đã được kiểm tra tính hợp lệ của ứng dụng.

Nếu cần **đưa lại** file về managed node, đó là chiều ngược lại và cần module như `copy` hoặc `template` với cơ chế kiểm tra, xác thực và chính sách rollout riêng. `fetch` không tự biến file thu thập thành bước rollback an toàn.

## 11. Bài tập thực hành có tiêu chí

Thực hành trên một control node có Ansible và ít nhất một Linux managed node được cấp quyền. Những bài chỉ đọc hoặc lấy file phải tuân theo chính sách thu thập dữ liệu của môi trường.

1. **Đọc bằng slurp:** sử dụng `/etc/os-release`, đăng ký kết quả `os_release_raw`, xác định `content`, `encoding`, `source` và giải mã text bằng `b64decode`.
2. **Giảm rò rỉ log:** thay việc in toàn bộ nội dung bằng thông báo chỉ chứa số dòng hoặc một trường không nhạy cảm.
3. **Thu thập bằng fetch:** lưu cùng file về `./collected/` từ hai host, kiểm tra vì sao tên host và đường dẫn nguồn được thêm vào cây thư mục.
4. **Kiểm chứng flat:** dùng `flat: true` với `dest: "./flat/{{ inventory_hostname }}/"` để bảo đảm hai host không ghi đè nhau. Giải thích điều gì sẽ xảy ra nếu cả hai ghi vào `./flat/`.
5. **File tùy chọn:** dùng `stat` và `when` để chỉ fetch `/var/log/myapp/status.txt` khi file tồn tại; ghi thông báo rõ ràng khi không có file.
6. **File bắt buộc:** dùng `assert` để play báo lỗi nếu file `/etc/os-release` không tồn tại; phân biệt lỗi thiếu file với lỗi không đủ quyền đọc.
7. **Hiệu năng:** so sánh một file text nhỏ với file log cỡ lớn, chọn `slurp`/`fetch` và giải thích chi phí RAM, Base64 và tác động của `become`.
8. **Bảo mật:** giả định file cần thu thập chứa token. Thiết kế nơi lưu, quyền truy cập, `no_log`, phạm vi host và chính sách lưu trữ thích hợp, không in token ra log.

**Tiêu chí đạt:** bạn xác định đúng chiều truyền file, dùng `slurp` để giải mã văn bản trong registered variable, dùng `fetch` để thu thập file theo từng host không va chạm, xử lý được file thiếu có chủ đích và nêu được giới hạn về RAM, quyền truy cập cùng bảo vệ dữ liệu.

## 12. Tài liệu tham khảo chính thức

- [Ansible — ansible.builtin.slurp module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/slurp_module.html): tham số `src`, kết quả `content`/`encoding`/`source`, hỗ trợ Windows và lưu ý bộ nhớ.
- [Ansible — ansible.builtin.fetch module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/fetch_module.html): `dest`, `flat`, `validate_checksum`, `fail_on_missing` và hiệu năng khi `become`.
- [Ansible — ansible.builtin.b64decode filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/b64decode_filter.html): giải mã text Base64 và giới hạn khi xử lý binary.
- [Ansible — ansible.builtin.stat module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): kiểm tra file tồn tại, `isreg` và xử lý symlink.
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): `register`, kết quả task và truy cập biến theo host.
- [Ansible — Check and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): kiểm tra giới hạn và mô phỏng thay đổi trước khi thực thi.
