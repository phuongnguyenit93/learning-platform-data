# Sao chép nội dung bằng copy và phân biệt nguồn local với remote_src

## Mục tiêu bài học

Trong chương **Tệp và mẫu** của Ansible, bạn sẽ thường đưa một file cấu hình từ dự án quản trị lên máy đích, sao chép một file đã có ngay trên máy đích, hoặc tạo một file nhỏ từ nội dung viết trong playbook. Sau bài học, bạn có thể:

- Hiểu hướng di chuyển của dữ liệu trong module `ansible.builtin.copy` và vai trò của **control node** với **managed node**.
- Phân biệt `src` mặc định được đọc ở control node với `src` có `remote_src: true` được đọc trên managed node.
- Sử dụng `content` để tạo file từ chuỗi cố định, hiểu khi nào nên chuyển sang `ansible.builtin.template` để render biến Jinja2.
- Cấu hình `dest`, `owner`, `group`, `mode`, `backup`, `force`, `directory_mode` và xử lý đường dẫn thư mục.
- Giải thích tính idempotent, kiểm tra kết quả bằng `stat`, xem trước bằng `--check --diff` và phòng tránh lộ bí mật.
- Chọn đúng module khi cần lấy file từ máy đích về control node hoặc đồng bộ số lượng lớn file.

Đây là kỹ năng nền tảng để tổ chức playbook, roles và collections quản lý cấu hình hạ tầng nhất quán. Một playbook chỉ nên sao chép đúng file đến đúng máy với quyền phù hợp; khi chạy lại, trạng thái đã đúng không cần bị ghi lại vô ích.

## 1. copy hoạt động ở đâu?

`ansible.builtin.copy` là module có nhiệm vụ **đặt file hoặc cấu trúc thư mục tại đường dẫn trên managed node**. Nguồn có thể nằm ở control node hoặc ngay trên managed node, tùy tham số `remote_src`.

```text
            Mặc định: remote_src: false
  Control node                          Managed node
  project/files/app.conf
          |                                    |
          +------------- copy ----------------> /etc/example/app.conf

            remote_src: true
  Control node                          Managed node
  playbook                              /opt/staging/app.conf
          |                                    |
          +--- yêu cầu thực thi --------------> +--- copy nội bộ ---> /etc/example/app.conf

            content: "..."
  Playbook trên control node            Managed node
  chuỗi cố định                         /etc/example/banner.txt
          |                                    |
          +------------- copy ----------------> file mới
```

**Ba dạng phổ biến:**

| Dạng | Nguồn nội dung được lấy từ đâu? | Đích luôn ở đâu? |
| --- | --- | --- |
| `src: files/app.conf`, `remote_src` mặc định `false` | Đường dẫn trên **control node** (thường trong dự án Ansible) | Managed node |
| `src: /opt/staging/app.conf`, `remote_src: true` | Đường dẫn có sẵn trên **chính managed node đang được quản lý** | Cùng managed node |
| `content: "hello"` | Chuỗi nội dung được cung cấp cho task | Managed node |

Đặt `remote_src: true` **không** có nghĩa là “copy file từ một managed node A sang managed node B”. Nó có nghĩa file `src` đã có trên **host hiện tại**; module thực hiện bản sao trên host đó.

Module này thuộc `ansible-core`, tên đầy đủ nên dùng là `ansible.builtin.copy` để tránh nhầm với module trong collection khác.

Tài liệu chính thức: [ansible.builtin.copy](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html).

## 2. Cú pháp cơ bản và những tham số thiết yếu

Ví dụ đưa file tĩnh từ control node lên một máy Linux:

```yaml
- name: Dua file cau hinh tu repository len managed node
  ansible.builtin.copy:
    src: files/app.conf
    dest: /etc/example/app.conf
    owner: root
    group: root
    mode: "0644"
  become: true
```

Ý nghĩa từng trường:

| Tham số | Ý nghĩa | Điểm cần chú ý |
| --- | --- | --- |
| `src` | Đường dẫn file/thư mục nguồn | Mặc định được tìm trên **control node** |
| `dest` | Đường dẫn kết quả trên managed node | Nên dùng đường dẫn tuyệt đối; đích phải phù hợp loại nguồn |
| `remote_src` | Chọn nơi tìm `src` | `false` mặc định: control; `true`: managed |
| `content` | Tạo nội dung trực tiếp từ một chuỗi | Dùng thay cho `src`, chỉ phù hợp đích là file |
| `owner` | Chủ sở hữu file/thư mục đích | Cần quyền phù hợp, thường `become` khi là `root` |
| `group` | Nhóm sở hữu đích | Không giả định nhóm có mặt trên mọi hệ điều hành |
| `mode` | Quyền file/thư mục đích | Nên ghi dưới dạng chuỗi như `"0644"` |
| `backup` | Sao lưu file đích cũ khi cần thay | Mặc định `false` |
| `force` | Khi `false`, không thay nội dung file đích đã tồn tại | Mặc định `true`: thay nếu nội dung khác |
| `directory_mode` | Quyền của **thư mục mới** được tạo trong quá trình copy cây thư mục | Không thay quyền các thư mục đã tồn tại |
| `validate` | Chạy lệnh kiểm tra file tạm trước khi thay đích | Lệnh kiểm tra chạy trên managed node và phải chứa `%s` |

Một lỗi thường gặp là nhầm `become` với `remote_src`. `become: true` giúp Ansible chạy tác vụ dưới quyền người dùng được cho phép trên managed node; nó **không** khiến `src` chuyển từ control node sang managed node. Muốn dùng file nguồn đã có trên managed node, phải khai báo `remote_src: true`.

## 3. Sao chép file tĩnh từ control node (mặc định)

Giả sử có dự án:

```text
ansible-project/
├── inventory.ini
├── deploy.yml
└── files/
    └── app.conf
```

Nội dung `files/app.conf`:

```ini
# Cau hinh mau - khong co secret
environment=staging
log_level=info
max_connections=100
```

Inventory thử nghiệm:

```ini
[lab]
lab01 ansible_host=192.0.2.10 ansible_user=deploy
```

IP `192.0.2.10` thuộc dải tài liệu, cần thay bằng máy Linux thực tế mà bạn có quyền quản lý nếu muốn chạy qua SSH.

Tạo `deploy.yml`:

```yaml
---
- name: Trien khai file tinh tu control node
  hosts: lab
  gather_facts: false
  become: true

  tasks:
    - name: Tao thu muc chua cau hinh
      ansible.builtin.file:
        path: /etc/example
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Copy file ung dung
      ansible.builtin.copy:
        src: files/app.conf
        dest: /etc/example/app.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
```

Lệnh chạy (sau khi kiểm tra inventory và quyền SSH/sudo):

```bash
ansible-playbook -i inventory.ini deploy.yml --limit lab01
```

Ansible đọc `files/app.conf` **trên control node**, truyền nội dung qua connection plugin đến `lab01`, đặt file tại `/etc/example/app.conf` với quyền dự kiến. Khi kiểm tra `src`, Ansible sử dụng hệ thống đường dẫn tìm file tương ứng với playbook/role; ghi rõ `files/app.conf` như ví dụ giúp người học biết chính xác file trong dự án.

**Điều kiện quan trọng:** Khi `src` là file và `dest` chỉ tới một file, Ansible **không tự tạo thư mục cha** nếu thư mục ấy chưa tồn tại. Bước `ansible.builtin.file` trước đó chủ động tạo `/etc/example`; bỏ bước này có thể khiến task copy thất bại.

### 3.1. Những gì xảy ra nếu file đã tồn tại?

Nếu file đích có cùng nội dung và metadata phù hợp, chạy lại task thường trả `ok` và `changed: false`. Nếu nội dung hoặc quyền khác, Ansible có thể báo `changed: true` và đưa đích về trạng thái đã khai báo.

Chính sách `backup: true` yêu cầu Ansible tạo bản backup của file đích khi nó được thay thế. Không dùng backup làm chiến lược quản lý phiên bản duy nhất: cần giới hạn nơi lưu, dọn bản cũ theo chính sách và hiểu rằng backup có thể chứa nội dung cấu hình nhạy cảm.

## 4. Sao chép nội bộ managed node với remote_src: true

Giả sử **trên lab01** đã có file `/opt/staging/app.conf`; file này không tồn tại trong repository trên control node. Bạn muốn sao chép nó tới `/etc/example/app.conf`.

```yaml
---
- name: Copy file da ton tai tren managed node
  hosts: lab
  gather_facts: false
  become: true

  tasks:
    - name: Tao thu muc dich
      ansible.builtin.file:
        path: /etc/example
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Copy file ngay tren host dang quan ly
      ansible.builtin.copy:
        src: /opt/staging/app.conf
        dest: /etc/example/app.conf
        remote_src: true
        mode: preserve
        backup: true
```

Đường đi:

```text
lab01:/opt/staging/app.conf
             |
             | ansible.builtin.copy (remote_src: true)
             v
lab01:/etc/example/app.conf
```

Không có thao tác đọc file nguồn từ control node để chuyển qua SSH. Nếu `lab01` không có `/opt/staging/app.conf`, task sẽ thất bại **dù control node có file cùng đường dẫn**. Ngược lại, khi để `remote_src: false`, Ansible tìm `/opt/staging/app.conf` ở control node, nên cũng có thể báo `Could not find or access...`.

**Về quyền truy cập:** Với `remote_src: true`, tiến trình thực thi module trên managed node phải **đọc được nguồn** và **ghi được đích**. `become: true` chỉ có hiệu quả khi tài khoản kết nối được cấp quyền chuyển danh tính; nó không vượt qua chính sách sudo/su.

### 4.1. Lưu ý riêng của remote_src

Tài liệu `ansible.builtin.copy` nêu các giới hạn cần kiểm tra:

- `remote_src: true` hỗ trợ sao chép đệ quy các thư mục từ Ansible 2.8.
- Khi dùng `remote_src`, lựa chọn `mode: preserve` là chế độ được tài liệu xác định hỗ trợ. Tập ví dụ dùng chính chế độ này, để đích kế thừa quyền nguồn. Đối với quyền khác, có thể dùng task `ansible.builtin.file` tiếp theo hoặc thiết kế nguồn phù hợp.
- **Tự giải mã file Vault ở nguồn không hoạt động với `remote_src: true`**. Không giả định `decrypt: true` giải mã file đang nằm trên managed node.
- Không nên dùng `remote_src: true` để che giấu một vấn đề truyền file từ control node. Hãy xác định nguồn có thật ở đâu trước khi chọn.

Với ứng dụng cần đặt quyền file đích chính xác khác nguồn, ví dụ muốn `0600`, có thể kết hợp:

```yaml
- name: Copy file noi bo
  ansible.builtin.copy:
    src: /opt/staging/app.conf
    dest: /etc/example/app.conf
    remote_src: true
    mode: preserve
  become: true

- name: Dat quyen dich theo chinh sach
  ansible.builtin.file:
    path: /etc/example/app.conf
    state: file
    owner: root
    group: root
    mode: "0600"
  become: true
```

Khi có yêu cầu bí mật, cần kiểm tra cả quyền trên nguồn staging và file đích sau khi sao chép; bước copy có thể tạo bản sao chứa cùng dữ liệu nhạy cảm.

## 5. Tạo file từ nội dung inline với content

Nếu file rất ngắn, hoàn toàn tĩnh, có thể ghi trực tiếp chuỗi:

```yaml
- name: Tao banner co dinh
  ansible.builtin.copy:
    content: |
      managed_by=ansible
      environment=lab
    dest: /tmp/ansible-banner.txt
    mode: "0644"
```

Ở đây:

- `content` là **chuỗi nội dung**, nên không cần file `src` riêng.
- Dấu `|` trong YAML giữ các dòng xuống hàng và tạo newline ở cuối nếu chuỗi có kết thúc theo block literal mặc định.
- `dest` vẫn là file trên managed node.
- `src` và `content` là **hai cách cấp nội dung thay thế nhau**; không đặt cả hai trong cùng task.

Với chuỗi một dòng:

```yaml
- name: Tao thong bao ngan
  ansible.builtin.copy:
    content: "He thong duoc quan ly boi Ansible\n"
    dest: /tmp/ansible-managed.txt
    mode: "0644"
```

Nếu cần nhúng nhiều biến Jinja2, if/for, hoặc tạo file cấu hình có định dạng phức tạp, hãy dùng **`ansible.builtin.template`**. Tài liệu module copy cảnh báo sử dụng biến trong `content` có thể gây kết quả khó dự đoán; ví dụ lý tưởng của `content` là **văn bản tĩnh**.

Ví dụ so sánh:

| Yêu cầu | Module phù hợp |
| --- | --- |
| Đưa nguyên file `files/app.conf` lên máy đích | `copy` với `src` mặc định |
| Chép file `/opt/staging/app.conf` đã có trên managed node | `copy` với `remote_src: true` |
| Tạo file tĩnh vài dòng từ playbook | `copy` với `content` |
| Render `app_port`, `inventory_hostname`, Jinja2 `for`/`if` | `template` với `src: .j2` |

## 6. Sao chép thư mục: dấu gạch chéo cuối src làm thay đổi kết quả

`copy` có thể sao chép đệ quy cả thư mục. Với cây nguồn **trên control node**:

```text
files/
└── site/
    ├── index.html
    └── assets/
        └── logo.svg
```

Hai cách viết `src` cho kết quả khác nhau:

### 6.1. src kết thúc bằng dấu /

```yaml
- name: Copy NOI DUNG cua thu muc site
  ansible.builtin.copy:
    src: files/site/
    dest: /srv/www/site/
    directory_mode: "0755"
    mode: "0644"
  become: true
```

Dấu `/` cuối `site/` khiến **các thành phần bên trong** thư mục được sao chép vào đích. Kết quả:

```text
/srv/www/site/
├── index.html
└── assets/
    └── logo.svg
```

### 6.2. src không kết thúc bằng dấu /

```yaml
- name: Copy BAO GOM ca thu muc site
  ansible.builtin.copy:
    src: files/site
    dest: /srv/www/
    directory_mode: "0755"
    mode: "0644"
  become: true
```

Lúc này thư mục `site` được sao chép **cùng với nội dung** vào `/srv/www/`, cho kết quả:

```text
/srv/www/
└── site/
    ├── index.html
    └── assets/
        └── logo.svg
```

Hai ví dụ giả định bạn có quyền ghi đích. Khi `src` là thư mục, `dest` phải đại diện cho thư mục; nếu cần tạo thư mục cha với quyền/chủ sở hữu cụ thể, có thể dùng task `file` trước.

**Phân biệt `mode` và `directory_mode`:** `mode` định nghĩa quyền cho đối tượng được copy theo quy tắc module; `directory_mode` dùng cho **thư mục mới sinh ra** khi copy đệ quy, không điều chỉnh lại quyền các thư mục đích đã tồn tại. Vì thư mục thường cần bit execute để có thể truy cập nội dung, nên cần chọn quyền thư mục riêng phù hợp. Khi đồng bộ cây thư mục lớn (hàng trăm file trở lên), tài liệu Ansible lưu ý copy đệ quy không tối ưu; có thể cân nhắc công cụ đồng bộ như `ansible.posix.synchronize` khi môi trường hỗ trợ.

## 7. Phân biệt hướng truyền dữ liệu với các module liên quan

Chọn module dựa trên **vị trí nguồn, đích và mục đích xử lý**:

| Module | Nguồn → đích | Dùng khi |
| --- | --- | --- |
| `ansible.builtin.copy` mặc định | Control node → Managed node | Đẩy file tĩnh, file cấu hình mẫu |
| `ansible.builtin.copy` với `remote_src: true` | Managed node → Cùng managed node | Tạo bản sao từ file staging/có sẵn |
| `ansible.builtin.template` | Template `.j2` trên control → File được render trên managed | Chèn biến, điều kiện và vòng lặp Jinja2 |
| `ansible.builtin.fetch` | Managed node → Control node | Thu file log/kết quả về máy điều khiển |
| `ansible.builtin.slurp` | Đọc file trên managed node → Biến chứa dữ liệu mã hóa base64 | Cần lấy nội dung file vào playbook để xử lý |
| `ansible.builtin.file` | Không sao chép nội dung | Tạo thư mục, đặt owner/mode, quản lý link, xóa |
| `ansible.builtin.stat` | Không sao chép nội dung | Đọc metadata, kiểm tra file có tồn tại, checksum |
| `ansible.posix.synchronize` | Đồng bộ giữa nguồn và đích theo cơ chế rsync | Cây file lớn hoặc yêu cầu hiệu năng phù hợp |

**Trường hợp thường bị nhầm:** Muốn lấy `/etc/example/app.conf` từ máy đích về control node thì không dùng `copy remote_src: true`. Hãy tìm hiểu `fetch`. Nếu muốn chuyển file từ server A sang server B, cần thiết kế luồng chuyển dữ liệu cụ thể (ví dụ fetch về control node rồi copy sang B, hoặc cơ chế đồng bộ phù hợp), kèm kiểm soát thông tin nhạy cảm và quyền giữa các máy.

## 8. Quyền, checksum và tính idempotent

### 8.1. mode: quyền phải có định dạng rõ ràng

Ví dụ quyền thường gặp trên Linux:

| `mode` | Nghĩa khái quát | Mục đích minh họa |
| --- | --- | --- |
| `"0644"` | Owner đọc/ghi; group và others đọc | File cấu hình không chứa secret |
| `"0600"` | Chỉ owner đọc/ghi | File chứa thông tin hạn chế truy cập |
| `"0755"` | Owner đọc/ghi/thực thi; group/others đọc/thực thi | Thư mục, file thực thi thích hợp |
| `"0640"` | Owner đọc/ghi; group đọc | File dùng chung cho nhóm được phép |
| `preserve` | Giữ permission từ nguồn | Hữu ích khi `remote_src: true` |

Nên **đặt mode là chuỗi có số 0 đầu** như `"0644"`. Viết `mode: 644` có thể khiến YAML hiểu là số thập phân rồi Ansible diễn giải permission theo cách không mong muốn. Nếu không đặt `mode`, quyền của file mới có thể phụ thuộc `umask`, còn file đích đã có có thể giữ permission hiện tại. Đừng dựa vào mặc định khi tạo file nhạy cảm.

### 8.2. Copy có sửa file mỗi lần chạy không?

Thông thường, `copy` so sánh nội dung nguồn và đích (kèm các metadata được yêu cầu) để quyết định có cần cập nhật không:

```text
Đã có file đích?
      |
      +-- Chưa -> Tạo file (changed)
      |
      +-- Rồi -> Nội dung / metadata phù hợp?
                       |
                       +-- Có -> ok (không đổi)
                       |
                       +-- Không -> Điều chỉnh theo task (changed)
```

Vì thế khi chạy lặp lại cùng playbook trên cùng cấu hình, bạn mong đợi file không phải được ghi lại nếu đã ở trạng thái đúng. Đây là nguyên tắc **idempotency** trong tự động hóa cấu hình.

Có thể dùng `stat` để xem checksum và quyền trên managed node:

```yaml
- name: Xem metadata cua file dich
  ansible.builtin.stat:
    path: /etc/example/app.conf
    get_checksum: true
  register: copied_file

- name: In thong tin khong nhay cam
  ansible.builtin.debug:
    msg:
      - "exists={{ copied_file.stat.exists }}"
      - "mode={{ copied_file.stat.mode | default('missing') }}"
      - "checksum={{ copied_file.stat.checksum | default('missing') }}"
```

Checksum được tạo từ nội dung giúp nhận biết file có giống nhau, nhưng không nên coi checksum là một cách che giấu toàn bộ dữ liệu nhạy cảm. Trong môi trường đặc biệt, quyền đọc file hoặc cách tính checksum cũng có thể yêu cầu quyền phù hợp.

### 8.3. force: false là một chính sách khác

`force: true` (mặc định) nghĩa là khi nội dung khác, Ansible có thể thay file để đạt trạng thái yêu cầu. Nếu đặt:

```yaml
- name: Chi tao file lan dau neu chua ton tai
  ansible.builtin.copy:
    src: files/app.conf
    dest: /etc/example/app.conf
    force: false
    mode: "0644"
```

module **không thay nội dung file đích đã tồn tại** chỉ vì nội dung nguồn thay đổi. Đây là chính sách “tạo nếu thiếu”, thích hợp cho một số file được máy đích sửa cục bộ, nhưng nguy hiểm khi bạn kỳ vọng Ansible quản lý cấu hình chính xác theo repository. Các thiết lập metadata vẫn cần được xem xét theo hành vi module; `force: false` không phải lời cam kết vô hiệu hóa mọi thay đổi.

## 9. Sao lưu và validate nội dung trước khi thay file quan trọng

Với file có thể gây gián đoạn dịch vụ khi sai cú pháp, cân nhắc `backup: true` và `validate`.

Ví dụ với file cấu hình sudoers **trên Linux có visudo**, cần quyền quản trị:

```yaml
- name: Copy file sudoers co kiem tra cu phap
  ansible.builtin.copy:
    src: files/sudoers-demo
    dest: /etc/sudoers.d/ansible-demo
    owner: root
    group: root
    mode: "0440"
    backup: true
    validate: "/usr/sbin/visudo -cf %s"
  become: true
```

Cần chuẩn bị file `files/sudoers-demo` hợp lệ và kiểm tra chính sách sudoers trước khi chạy ví dụ. `validate` yêu cầu một lệnh kiểm tra với placeholder `%s` để thay bằng **đường dẫn file tạm** trên managed node. Khi lệnh kiểm tra trả lỗi, file không được đưa vào đích theo luồng hợp lệ.

Lệnh `validate` **không chạy qua shell thông thường**: các ký tự pipeline, redirect hoặc expansion không có ý nghĩa như khi truyền vào `ansible.builtin.shell`. Đối với kiểm tra phức tạp, có thể cung cấp một script kiểm tra chuyên dụng đã được quản lý trên managed node và gọi nó trong `validate`.

Một biến thể khác với `remote_src: true` có thể dùng để sao chép một file cấu hình có sẵn thành bản làm việc, rồi xác thực bản sao. Tuy nhiên, khi thao tác file quan trọng như sudoers hoặc sshd, hãy ưu tiên máy lab và xem trước thay đổi. Sao lưu giúp khôi phục nhanh hơn trong một số tình huống, nhưng **không thay thế kiểm tra cú pháp và quy trình rollback**.

## 10. Check mode, diff mode và bảo vệ dữ liệu nhạy cảm

`ansible.builtin.copy` hỗ trợ cả **check mode** và **diff mode**. Trước khi triển khai file cấu hình lên nhiều máy:

```bash
# Xác nhận tập host trước khi chạy
ansible-playbook -i inventory.ini deploy.yml --list-hosts

# Kiểm tra cú pháp playbook
ansible-playbook -i inventory.ini deploy.yml --syntax-check

# Xem trước trên một host được phép quản lý
ansible-playbook -i inventory.ini deploy.yml \
  --limit lab01 \
  --check --diff
```

`--check` dự đoán file nào sẽ thay đổi mà không ghi thay đổi mục tiêu, trong giới hạn hỗ trợ của các module trong play. `--diff` có thể hiển thị sự khác nhau giữa nội dung cũ và mới.

**Một giới hạn cần biết:** Khi playbook có task tạo thư mục, sau đó task copy vào chính thư mục ấy, trong check mode task tạo thư mục không thật sự tạo nó. Nếu thư mục chưa có sẵn, task copy phía sau có thể lỗi hoặc không phản ánh chính xác lượt chạy thật. Hãy chuẩn bị môi trường lab phù hợp và xác minh cấu trúc tiền đề trước khi dựa vào kết quả.

`--diff` đặc biệt nhạy cảm với file cấu hình chứa token, password hoặc khóa riêng. Khi nội dung có bí mật, cân nhắc:

```yaml
- name: Copy file nhay cam
  ansible.builtin.copy:
    src: files/secret.conf
    dest: /etc/example/secret.conf
    owner: root
    group: root
    mode: "0600"
  become: true
  no_log: true
  diff: false
```

`no_log: true` hạn chế log kết quả của task, còn `diff: false` ngăn công bố nội dung diff cho task đó. Dữ liệu bí mật trong repository cần được bảo vệ bằng **Ansible Vault** hoặc secret manager được tổ chức cho phép, không lưu dạng rõ trong Git.

### 10.1. Vault và remote_src không giống nhau

Với file Vault nằm trong dự án Ansible, `copy` mặc định có thể tự giải mã nội dung bằng khóa Vault được cung cấp cho lượt chạy khi `decrypt` cho phép. Ví dụ khi chạy:

```bash
ansible-playbook -i inventory.ini deploy.yml --ask-vault-pass
```

Nhưng nếu đặt `remote_src: true`, file nguồn đã nằm trên managed node và **cơ chế tự giải mã Vault từ nguồn bằng copy không hoạt động**. Không sao chép một file Vault còn mã hóa lên đích rồi giả định ứng dụng sẽ đọc được plaintext.

Quản lý khóa giải mã cũng là một phần an toàn hệ thống: không đẩy mật khẩu Vault, token hoặc khóa bí mật lên log và không coi `--diff` an toàn với nội dung nhạy cảm.

## 11. Lab tự chứa để thấy rõ remote_src

Để thực hành mà không cần SSH, bạn có thể chạy một playbook trên **localhost**. Khi dùng `connection: local`, control node và managed node logic là cùng một máy, nên không thể quan sát đường truyền qua mạng; tuy nhiên cách chọn `src` theo `remote_src` vẫn thể hiện rõ trong playbook.

Ví dụ dưới đây thực sự tạo một thư mục và các file thử nghiệm dưới `/tmp` **trên control node**. Chỉ chạy trong môi trường lab POSIX nơi bạn được phép ghi thư mục đó.

Tạo `copy-lab.yml`:

```yaml
---
- name: Kiem tra sao chep file voi remote_src
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    lab_dir: /tmp/ansible-copy-lab-example

  tasks:
    - name: Tao thu muc lab
      ansible.builtin.file:
        path: "{{ lab_dir }}"
        state: directory
        mode: "0755"

    - name: Tao file nguon tren managed node logic
      ansible.builtin.copy:
        content: |
          managed_by=ansible
          application=demo
        dest: "{{ lab_dir }}/source.conf"
        mode: "0640"

    - name: Sao chep file noi bo voi remote_src
      ansible.builtin.copy:
        src: "{{ lab_dir }}/source.conf"
        dest: "{{ lab_dir }}/cloned.conf"
        remote_src: true
        mode: preserve

    - name: Doc metadata nguon
      ansible.builtin.stat:
        path: "{{ lab_dir }}/source.conf"
        get_checksum: true
      register: source_info

    - name: Doc metadata ban sao
      ansible.builtin.stat:
        path: "{{ lab_dir }}/cloned.conf"
        get_checksum: true
      register: clone_info

    - name: Xac minh sao chep thanh cong
      ansible.builtin.assert:
        that:
          - source_info.stat.exists
          - clone_info.stat.exists
          - source_info.stat.checksum == clone_info.stat.checksum
          - source_info.stat.mode == clone_info.stat.mode
        fail_msg: "Ban sao khong khop noi dung hoac quyen voi nguon."
        success_msg: "Sao chep noi bo va preserve mode thanh cong."
```

Chạy:

```bash
ansible-playbook -i localhost, copy-lab.yml
```

Kết quả kỳ vọng: cả `source.conf` và `cloned.conf` được tạo; checksum và quyền tương ứng giống nhau. Chạy lại lệnh lần hai, các task copy/file thường không báo thay đổi nếu trạng thái đã đúng. Bài lab này tạo tệp dưới `/tmp`, nên bạn có thể xóa chúng bằng quy trình dọn lab phù hợp sau khi hoàn thành.

### 11.1. Thử remote_src: false trong môi trường có hai máy

Để thấy rõ sự khác biệt trên mạng, hãy chuẩn bị:

- Trên **control node** có tệp `files/app.conf`.
- Trên **managed node** có tệp `/opt/staging/app.conf`.
- Có inventory SSH hợp lệ và người dùng đủ quyền.

Sau đó thực hiện lần lượt hai task đã học ở mục 3 và 4. Với task thứ nhất, nguồn chỉ cần nằm ở control node. Với task thứ hai, nguồn phải tồn tại trên managed node đang được xử lý.

Đối với quản lý **nhiều host**, mỗi managed node phải có file `src` của chính mình nếu bạn dùng `remote_src: true`. Một file chỉ tồn tại trên `lab01` sẽ không tự có trên `lab02`.

## 12. Chẩn đoán những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `Could not find or access 'files/app.conf'` | File không có tại nơi Ansible tìm trên control node hoặc sai đường dẫn tương đối | Kiểm tra dự án, đường dẫn `src` và vai trò playbook/role |
| `Source ... not found` khi `remote_src: true` | File không có trên managed node tương ứng | Dùng `ansible.builtin.stat` kiểm tra nguồn trên host đó |
| Đặt `src: /opt/staging/file` mà Ansible tìm trên controller | Quên `remote_src: true` | Xác định file thực sự nằm ở máy nào |
| `Permission denied` khi copy tới `/etc` | Tài khoản kết nối không đủ quyền ghi, become chưa được phép | Kiểm tra `become` và chính sách sudo/su |
| Không đọc được file nguồn khi `remote_src: true` | Người chạy module trên managed node thiếu quyền đọc nguồn | Kiểm tra owner/mode và quyền thực thi |
| `Destination directory ... does not exist` | File đích chỉ ra đường dẫn có thư mục cha chưa có | Tạo thư mục bằng `ansible.builtin.file` trước |
| File đích có mode kỳ lạ | Viết `mode: 644` thay vì chuỗi octal | Dùng `mode: "0644"` hoặc biểu diễn symbolic |
| File đã tồn tại nhưng không cập nhật nội dung | `force: false` hoặc dữ liệu nguồn không thay đổi | Xem `force`, checksum và metadata |
| Sao chép thư mục có thêm một cấp không mong muốn | Thiếu hoặc thừa `/` cuối `src` | Kiểm tra quy tắc copy nội dung/bao gồm cả thư mục |
| Bản sao remote không giải mã được Vault | `remote_src: true` không tự giải mã file Vault | Giải mã/triển khai qua cơ chế được Ansible hỗ trợ và bảo vệ bí mật |
| `validate` báo lỗi | Nội dung chưa hợp lệ, validator không có trên host, quyền thực thi không đủ | Thử với file lab, kiểm tra lệnh và `%s` |
| `--check` lỗi khi thư mục đích chưa tồn tại | Task tạo thư mục trước đó chỉ được mô phỏng | Chuẩn bị tiền đề trước hoặc đánh giá check mode trong ngữ cảnh |
| Diff hiển thị bí mật | Task chứa secret nhưng bật `--diff` | Dùng `diff: false`, `no_log: true` và kiểm soát output |
| Chạy copy thư mục lớn quá chậm | Copy đệ quy không tối ưu cho rất nhiều file | Cân nhắc `synchronize` hoặc quy trình đóng gói/phân phối hợp lý |

Quy trình chẩn đoán:

1. Xác định **máy giữ file nguồn**: control node hay managed node.
2. Kiểm tra giá trị `src`, `remote_src` và vị trí tìm file.
3. Kiểm tra đường dẫn `dest`, thư mục cha và quyền người dùng chạy task.
4. So sánh nội dung, checksum và mode, xác nhận `force` và `backup`.
5. Khi tác vụ có nguy cơ ảnh hưởng dịch vụ, xem trước `--check --diff` trong lab có đủ tiền đề; kiểm soát bí mật trong log.

## 13. Bài thực hành và câu hỏi tự kiểm tra

### Bài thực hành 1: nhận biết chiều dữ liệu

Với các tình huống sau, hãy chọn `src` và `remote_src`:

| Tình huống | Gợi ý giải pháp |
| --- | --- |
| Tệp `files/nginx.conf` nằm trong repository trên control node, cần đưa lên `/etc/nginx/nginx.conf` | `copy src: files/nginx.conf`, để mặc định `remote_src: false` |
| File `/opt/staging/nginx.conf` đã có trên mỗi managed node, muốn đặt sang `/etc/nginx/nginx.conf` | `copy remote_src: true`, `src: /opt/staging/nginx.conf` |
| Cần tạo file `/tmp/message.txt` chỉ chứa vài dòng tĩnh | `copy content: ...` |
| Cần tạo file có `{{ inventory_hostname }}` và `{{ app_port }}` | `template` với file `.j2` |
| Cần mang file log từ managed node về control node | `fetch` |

Tự giải thích tại sao `remote_src: true` không gửi file giữa hai managed node khác nhau.

### Bài thực hành 2: kiểm chứng tính idempotent

Chạy `copy-lab.yml` ở mục 11 hai lần:

1. Ghi nhận task nào báo `changed` ở lần đầu.
2. Chạy lại không thay đổi input, ghi nhận `ok` và `changed: false` của các bước đã đạt trạng thái mong muốn.
3. Đổi nội dung `content` thành `application=demo2`, chạy lại và quan sát file nguồn lẫn bản sao đổi tương ứng.
4. Dùng `stat` kiểm tra checksum hai file sau khi chạy; kiểm tra `mode` của bản sao có được giữ từ nguồn.
5. Giải thích tác dụng của `mode: preserve` đối với file copy nội bộ.

### Bài thực hành 3: lập kế hoạch triển khai file production

Giả sử bạn cần đưa `nginx.conf` lên nhiều máy web. Hãy thiết kế một playbook có:

- Inventory và host pattern được kiểm tra bằng `--list-hosts`.
- Thư mục đích và quyền được khai báo rõ.
- Module `copy` đúng chiều dữ liệu.
- `backup: true` nếu có chính sách giữ bản cũ.
- `validate` khi có công cụ kiểm tra cú pháp tương ứng.
- `--check --diff` trên một máy thử nghiệm trước khi thay đổi thật, đồng thời tắt diff cho file chứa bí mật.

Lưu ý các bước tạo directory, đổi owner hoặc khởi động lại service có thể làm thay đổi trạng thái hệ thống; chỉ chạy trên máy mà bạn được phép quản lý.

### Câu hỏi tự kiểm tra

1. `src` mặc định của `ansible.builtin.copy` được đọc trên control node hay managed node?
2. `remote_src: true` thay đổi **điều gì** và **không thay đổi điều gì**?
3. Vì sao một file có ở control node chưa đủ để task `remote_src: true` chạy thành công?
4. Khi dùng `content`, có cần file nguồn `src` không?
5. Khi cần chèn biến Jinja2 vào file cấu hình, vì sao nên ưu tiên `template`?
6. Khác biệt giữa `src: files/site/` và `src: files/site` khi sao chép thư mục?
7. Vì sao `mode: "0644"` đáng tin cậy hơn `mode: 644`?
8. Khi nào `force: false` hợp lý, và khi nào nó gây ra cấu hình cũ không được cập nhật?
9. `backup: true` và `validate` bảo vệ quá trình thay đổi file theo những cách nào?
10. Vì sao không nên bật `--diff` cho file chứa secret? Với `remote_src: true`, điều gì xảy ra với việc tự giải mã file Vault?
11. Muốn tải file từ managed node về control node, nên dùng module nào?
12. Chạy lại cùng playbook khi file đã ở trạng thái đúng thì thường mong đợi `changed` là gì?

**Tiêu chí hoàn thành:** Bạn chọn đúng nơi đọc `src`, đặt được file với đường dẫn và quyền mong muốn, giải thích được kết quả chạy lại, và biết khi nào cần `template`, `fetch`, `stat` hoặc kiểm tra trước bằng check mode.

## Tài liệu tham khảo

- [Ansible — ansible.builtin.copy](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html)
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — ansible.builtin.file](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html)
- [Ansible — ansible.builtin.stat](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
- [Ansible — ansible.builtin.fetch](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/fetch_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)

