# Quản lý thư mục, tệp, liên kết và quyền bằng ansible.builtin.file

## 1. Bài toán: đưa cấu trúc filesystem về trạng thái mong muốn

Trong vận hành hạ tầng bằng Ansible, trước khi triển khai ứng dụng thường phải tạo thư mục cấu hình, chuẩn hóa chủ sở hữu, đặt quyền truy cập, tạo liên kết đến bản phát hành hiện tại và xóa những đường dẫn không còn cần thiết. Nếu thực hiện bằng một chuỗi lệnh shell thủ công, kết quả dễ khác nhau giữa các máy, việc chạy lại có thể gây lỗi và khó biết chính xác những gì đã đổi.

Module **`ansible.builtin.file`** dùng để quản lý **trạng thái và thuộc tính của đường dẫn trên managed host**: thư mục, tệp đã tồn tại, tệp rỗng, symbolic link, hard link và việc xóa đường dẫn. Nó hỗ trợ các thuộc tính như `owner`, `group` và `mode`.

Ví dụ:

~~~yaml
- name: Bảo đảm thư mục cấu hình tồn tại với quyền phù hợp
  ansible.builtin.file:
    path: /etc/example-app
    state: directory
    owner: root
    group: root
    mode: '0750'
  become: true
~~~

Task này diễn đạt **trạng thái mong muốn**. Khi chạy trên một máy Linux có quyền phù hợp, Ansible tạo thư mục nếu chưa có; nếu đã có, module so sánh và điều chỉnh những thuộc tính được khai báo. Nếu mọi thứ đã đúng, lần chạy sau thường báo `ok` thay vì `changed`.

Tuy nhiên, `file` **không phải module để viết nội dung tùy ý vào một tệp**. Khi cần sao chép tệp từ control node, dùng `ansible.builtin.copy`; khi cần dựng nội dung từ biến Jinja2, dùng `ansible.builtin.template`. Đây là khác biệt nền tảng của chương “Tệp và mẫu”.

| Nhu cầu | Module thường phù hợp |
|---|---|
| Tạo thư mục, điều chỉnh quyền, tạo/xóa link, xóa đường dẫn | `ansible.builtin.file` |
| Đưa tệp tĩnh hoặc nội dung trực tiếp tới máy đích | `ansible.builtin.copy` |
| Render tệp cấu hình từ mẫu Jinja2 | `ansible.builtin.template` |
| Kiểm tra một đường dẫn, metadata và kiểu tệp | `ansible.builtin.stat` |
| Tạo nội dung theo từng dòng có kiểm soát | `ansible.builtin.lineinfile` hoặc `ansible.builtin.blockinfile` |
| Thu thập tệp từ máy đích về control node | `ansible.builtin.fetch` |

`ansible.builtin.file` thao tác trên **filesystem của host đang thực thi task**. Theo mặc định đó là managed host được chọn bởi `hosts`; nếu play dùng `connection: local` hoặc task có `delegate_to`, vị trí thực thi có thể khác. Đường dẫn `path` không được hiểu là đường dẫn trong repository trên control node chỉ vì playbook được khởi chạy từ đó.

## 2. Hiểu các trạng thái của `file`

Tham số `state` là trọng tâm của module. Các trạng thái thường dùng:

| `state` | Hành vi chính | Điều cần nhớ |
|---|---|---|
| `directory` | Bảo đảm đường dẫn là thư mục | Có thể tạo các thư mục trung gian cần thiết |
| `file` | Quản lý thuộc tính của **tệp đã tồn tại** | **Không tạo tệp mới** nếu đường dẫn chưa tồn tại |
| `touch` | Tạo tệp rỗng nếu chưa có; cập nhật timestamp khi có | Mặc định thường làm thay đổi access/modify time ở các lần chạy |
| `link` | Bảo đảm đường dẫn đích là **symbolic link** tới `src` | Link chứa đường dẫn tham chiếu, không sao chép nội dung |
| `hard` | Bảo đảm đường dẫn đích là **hard link** tới `src` | Chia sẻ inode, thường phải cùng filesystem |
| `absent` | Bảo đảm đường dẫn không tồn tại | Nếu là thư mục, có thể xóa **toàn bộ nội dung bên trong** |

Sơ đồ chọn trạng thái:

~~~mermaid
flowchart TD
    A["Mục tiêu đối với một đường dẫn"] --> B{"Loại thay đổi?"}
    B -->|"Cần thư mục"| D["state: directory"]
    B -->|"Tệp đã có, chỉnh owner/mode"| F["state: file"]
    B -->|"Cần tệp rỗng"| T["state: touch"]
    B -->|"Tạo liên kết mềm"| L["state: link"]
    B -->|"Tạo liên kết cứng"| H["state: hard"]
    B -->|"Xóa đường dẫn"| X["state: absent"]
    D --> C["Kiểm tra owner/group/mode"]
    F --> C
    T --> C
    L --> V["Kiểm tra src và dest"]
    H --> V
    X --> R["Xác minh phạm vi trước khi chạy"]
~~~

**Lưu ý về idempotence:** “Ansible chạy lại an toàn” là mục tiêu nhưng phải xét từng trạng thái. `state: touch` mặc định cập nhật thời gian truy cập/chỉnh sửa nên có thể báo `changed` mỗi lần chạy. `state: absent` có thể idempotent về trạng thái cuối cùng nhưng vẫn nguy hiểm nếu chọn nhầm đường dẫn.

## 3. Tham số chung: `path`, `owner`, `group` và `mode`

### 3.1. `path` và `dest`

`path` là đường dẫn trên host nơi module được thực thi. `dest` hoặc `name` là các tên đồng nghĩa được module hỗ trợ trong những ngữ cảnh tương ứng; để đọc playbook dễ dàng, nên thống nhất dùng `path` cho các task quản lý đường dẫn.

~~~yaml
- name: Đặt quyền cho tệp cấu hình đã tồn tại
  ansible.builtin.file:
    path: /etc/example-app/app.conf
    state: file
    owner: root
    group: example
    mode: '0640'
  become: true
~~~

Task này **không ghi nội dung** vào `app.conf` và **không tạo** tệp nếu nó chưa tồn tại. Nếu cần nội dung cấu hình, phải tạo bằng `copy` hoặc `template` trước.

### 3.2. `owner` và `group`

Hai tham số xác định chủ sở hữu và nhóm của đường dẫn theo hệ điều hành máy đích:

~~~yaml
owner: appuser
group: appgroup
~~~

User và group phải tồn tại hoặc được quản lý trước đó bằng module phù hợp, chẳng hạn `ansible.builtin.user` và `ansible.builtin.group`. Đặt `owner: appuser` không tự tạo user `appuser`.

Cần đặc biệt chú ý đến giá trị chỉ gồm chữ số: Ansible có thể hiểu đó là ID số thay vì tên tài khoản. Trong cấu hình dài hạn, nên dùng tên người dùng và nhóm rõ ràng; tránh tên tài khoản chỉ gồm các chữ số.

Thay đổi ownership trên Linux thường cần quyền phù hợp. Trong playbook thực tế, những đường dẫn hệ thống như `/etc` hoặc `/opt` thường cần `become: true` cùng chính sách `sudo` được cấp trước.

### 3.3. `mode` và quyền Unix

`mode` đặt permission bits của tệp hoặc thư mục. Quy tắc phổ biến là đọc theo **owner / group / others**:

| Mode | Owner | Group | Others | Tình huống minh họa |
|---|---|---|---|---|
| `'0644'` | đọc, ghi | đọc | đọc | Tệp cấu hình công khai |
| `'0640'` | đọc, ghi | đọc | không quyền | Tệp cấu hình hạn chế |
| `'0600'` | đọc, ghi | không quyền | không quyền | Tệp nhạy cảm chỉ owner truy cập |
| `'0755'` | đọc, ghi, thực thi | đọc, thực thi | đọc, thực thi | Thư mục hoặc script công khai phù hợp |
| `'0750'` | đọc, ghi, thực thi | đọc, thực thi | không quyền | Thư mục dành cho nhóm vận hành |
| `'0700'` | đọc, ghi, thực thi | không quyền | không quyền | Thư mục riêng tư |

Giá trị mode theo kiểu **octal** cần được viết đúng trong YAML. Cách ít gây nhầm nhất là đặt **chuỗi có dấu nháy**, ví dụ:

~~~yaml
mode: '0644'
~~~

Không nên viết số không có dấu nháy như `mode: 644`: giá trị số có thể bị diễn giải khác với quyền octal mong muốn. Tùy trình phân tích YAML và ngữ cảnh, việc đặt số nguyên có số 0 đầu còn dễ gây nhầm.

Ansible cũng hỗ trợ dạng ký hiệu:

~~~yaml
mode: 'u=rw,g=r,o='
~~~

Dạng này diễn đạt quyền tương đương `0640`. Với nhiều tệp cần cùng quy tắc, sử dụng chuỗi octal nhất quán thường dễ so sánh và kiểm tra hơn.

**Quyền của thư mục khác quyền của tệp:** trên thư mục, bit `x` cho phép đi qua/truy cập mục bên trong khi có các quyền cần thiết. Một thư mục `0644` thường không dùng được theo cách mong muốn vì thiếu quyền traverse. Không lấy mode của tệp cấu hình áp nguyên cho thư mục.

## 4. Tạo và quản lý thư mục với `state: directory`

Một role triển khai ứng dụng có thể cần cấu trúc:

~~~text
/opt/example-app/
├── releases/
├── shared/
│   └── config/
└── current -> releases/release-v1
~~~

Để tạo thư mục:

~~~yaml
- name: Tạo thư mục dùng chung cho ứng dụng
  ansible.builtin.file:
    path: /opt/example-app/shared/config
    state: directory
    owner: appuser
    group: appgroup
    mode: '0750'
  become: true
~~~

Nếu các thư mục trung gian chưa tồn tại, module có thể tạo những phần cần thiết của đường dẫn. Tuy nhiên, **không nên mặc định mọi thư mục cấp cha đều phải cùng owner và quyền với cấp con**: trong môi trường thật, hãy định nghĩa các đường dẫn quan trọng bằng task riêng để quản lý chính xác.

Ví dụ nhiều thư mục với `loop`:

~~~yaml
- name: Chuẩn bị các thư mục chính
  ansible.builtin.file:
    path: "{{ item.path }}"
    state: directory
    owner: appuser
    group: appgroup
    mode: "{{ item.mode }}"
  loop:
    - {path: /opt/example-app/releases, mode: '0755'}
    - {path: /opt/example-app/shared, mode: '0750'}
    - {path: /opt/example-app/shared/config, mode: '0750'}
  become: true
~~~

Task dùng vòng lặp sẽ kiểm tra từng đường dẫn. Các biến `item.path` và `item.mode` chỉ là dữ liệu Jinja2 cho lần lặp; việc kết hợp `loop` không thay đổi ý nghĩa của module `file`.

### `recurse: true` và rủi ro đổi quyền hàng loạt

Với trạng thái `directory`, có thể yêu cầu áp dụng thuộc tính xuống những tệp và thư mục đã có bên trong:

~~~yaml
- name: Đồng bộ owner/group cho cây dữ liệu ứng dụng
  ansible.builtin.file:
    path: /opt/example-app/shared
    state: directory
    owner: appuser
    group: appgroup
    recurse: true
  become: true
~~~

Đây là thao tác mạnh: nó có thể đổi ownership của nhiều mục con, tốn thời gian và tác động lớn đến quyền truy cập. Chỉ dùng khi role thực sự sở hữu toàn bộ cây thư mục.

**Không nên kết hợp `recurse: true` với cùng một `mode` cho cả cây một cách tùy tiện.** Mode hợp lý của thư mục thường có bit `x`, trong khi nhiều tệp dữ liệu không nên thực thi. Nếu áp `'0755'` cho tất cả, các tệp vốn không thực thi có thể bị cấp quyền không cần thiết. Một chiến lược tốt hơn là tạo thư mục với mode phù hợp, quản lý từng tệp quan trọng với mode riêng và chỉ đệ quy khi cần.

## 5. Quản lý tệp đã có và tạo tệp rỗng

### 5.1. `state: file` chỉ chuẩn hóa thuộc tính

Ví dụ một task `template` đã tạo `/etc/example-app/app.conf`, sau đó muốn bảo đảm ownership và permission:

~~~yaml
- name: Bảo đảm metadata của tệp cấu hình đã có
  ansible.builtin.file:
    path: /etc/example-app/app.conf
    state: file
    owner: root
    group: example
    mode: '0640'
  become: true
~~~

Nếu tệp **chưa tồn tại**, `state: file` không tự tạo nội dung rỗng. Tùy trạng thái và các tham số, Ansible sẽ báo không tìm thấy hoặc không thực hiện thay đổi mong muốn. Vì vậy, hãy tạo tệp trước bằng module thích hợp.

### 5.2. `state: touch` để tạo tệp rỗng

~~~yaml
- name: Khởi tạo tệp đánh dấu nếu chưa có
  ansible.builtin.file:
    path: /var/lib/example-app/initialized.flag
    state: touch
    owner: appuser
    group: appgroup
    mode: '0640'
  become: true
~~~

`touch` có thể tạo tệp rỗng khi đường dẫn chưa tồn tại. Tuy nhiên, theo hành vi mặc định, nó cũng cập nhật **access time** và **modification time** nếu tệp đã tồn tại. Do đó, chạy lại task này có thể báo `changed`, dù nội dung tệp không đổi.

Khi mục tiêu chỉ là tạo tệp một lần, có thể kiểm tra trước bằng `stat`:

~~~yaml
- name: Kiểm tra tệp đánh dấu
  ansible.builtin.stat:
    path: /var/lib/example-app/initialized.flag
  register: flag_info

- name: Chỉ tạo tệp đánh dấu nếu chưa tồn tại
  ansible.builtin.file:
    path: /var/lib/example-app/initialized.flag
    state: touch
    mode: '0640'
  when: not flag_info.stat.exists
~~~

Nếu tệp có thể đã tồn tại với quyền sai, cần một task `state: file` riêng để chuẩn hóa quyền cho các lần chạy sau. Tình huống này cũng cần bảo đảm thư mục cha tồn tại trước.

Module `file` còn hỗ trợ những tùy chọn liên quan tới timestamp như `access_time` và `modification_time` khi cần kiểm soát thời gian thay đổi. Không nên lạm dụng thời gian “now” trong một task mong muốn kết quả ổn định sau nhiều lần chạy.

### 5.3. Nếu cần nội dung, dùng `copy` hoặc `template`

Ví dụ tệp cấu hình cố định:

~~~yaml
- name: Tạo tệp cấu hình cố định
  ansible.builtin.copy:
    dest: /etc/example-app/app.conf
    content: |
      mode=production
      enabled=true
    owner: root
    group: example
    mode: '0640'
  become: true
~~~

Ví dụ tệp biến đổi theo host:

~~~yaml
- name: Render cấu hình từ Jinja2
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/example-app/app.conf
    owner: root
    group: example
    mode: '0640'
  become: true
~~~

Hai module này có thể tự đặt owner/group/mode, nên không bắt buộc phải thêm task `file` ngay sau nếu cùng mục tiêu đã được quản lý đầy đủ. `src` của `template` và `copy` thông thường trỏ tới nguồn trên **control node**, khác với `src` của `file` khi tạo link: đó là đường dẫn **trên managed host**.

## 6. Symbolic link với `state: link`

Symbolic link (symlink, liên kết mềm) là một mục trong filesystem chứa **đường dẫn tham chiếu** tới tệp hoặc thư mục khác. Một kiểu triển khai thường gặp là giữ các bản phát hành bên dưới `releases/` và cho `current` trỏ đến bản đang phục vụ.

~~~text
/opt/example-app/
├── releases/
│   ├── release-v1/
│   └── release-v2/
└── current -> /opt/example-app/releases/release-v2
~~~

Task tạo symlink:

~~~yaml
- name: Chọn bản phát hành hiện tại bằng symbolic link
  ansible.builtin.file:
    src: /opt/example-app/releases/release-v2
    dest: /opt/example-app/current
    state: link
  become: true
~~~

Đối với `state: link`:

- `src` là **đường dẫn mà liên kết sẽ trỏ đến** trên máy đang thực thi task.
- `dest`/`path` là **vị trí đặt liên kết**.
- Module không sao chép nội dung của thư mục `release-v2` sang `current`.
- Thay `src` từ `release-v1` sang `release-v2` thay đổi đích tham chiếu của liên kết, không tự triển khai nội dung release.

### Liên kết tương đối

Symlink có thể dùng `src` tương đối. Đường dẫn tương đối được hiểu theo **thư mục chứa symlink**, không phải thư mục làm việc hiện tại của control node:

~~~yaml
- name: Tạo liên kết tương đối tới release-v2
  ansible.builtin.file:
    src: releases/release-v2
    dest: /opt/example-app/current
    state: link
  become: true
~~~

Với `dest: /opt/example-app/current`, liên kết `releases/release-v2` được hiểu tương đối từ `/opt/example-app/`. Nếu sau đó di chuyển nguyên cả cây thư mục tới vị trí khác, cách dùng link tương đối có thể hữu ích, miễn cấu trúc cây không đổi.

### Link đứt và `force`

Nếu `src` chưa tồn tại, tạo symlink thường cần chủ ý rõ ràng. Tham số `force: true` có thể cho phép tạo symlink trỏ tới nguồn chưa xuất hiện, hoặc thay thế một tệp đích đang cản việc tạo link trong những trường hợp module hỗ trợ.

~~~yaml
- name: Ví dụ chủ đích tạo liên kết tới đích sẽ có sau
  ansible.builtin.file:
    src: /opt/example-app/releases/future-release
    dest: /opt/example-app/current
    state: link
    force: true
  become: true
~~~

Đoạn trên **chỉ là minh họa tình huống có chủ đích**. Trong triển khai production, hãy xác minh release đã có, đúng quyền và đúng nội dung trước khi chuyển `current`; tránh dùng `force: true` như “cách sửa mọi lỗi link”.

Khi thao tác owner, group và mode đối với symlink, cần phân biệt **bản thân link** với **đường dẫn được link trỏ tới**. Tham số `follow` và khả năng hệ điều hành ảnh hưởng đối tượng được áp dụng metadata; không suy rằng đặt `mode` cho symlink sẽ thay đổi quyền của link theo cách giống tệp thường. Thực hành an toàn là quản lý quyền của **tệp/thư mục đích thực** bằng các task rõ ràng.

## 7. Hard link với `state: hard`

Hard link là một tên đường dẫn bổ sung tham chiếu tới **cùng inode/nội dung dữ liệu** trong filesystem. Khác symlink, hard link không chỉ lưu một chuỗi đường dẫn để trỏ tới tệp khác.

~~~yaml
- name: Tạo hard link tới tệp đã tồn tại
  ansible.builtin.file:
    src: /srv/example-app/config/app.conf
    dest: /srv/example-app/config/app-backup-link.conf
    state: hard
  become: true
~~~

| Đặc điểm | Symbolic link | Hard link |
|---|---|---|
| Trỏ theo | Đường dẫn tới đích | Cùng inode của tệp |
| Có thể khác filesystem | Thông thường có | Thông thường **không** |
| Đích bị xóa/đổi tên | Link có thể bị đứt | Tên hard link còn lại vẫn tham chiếu nội dung |
| Liên kết tới thư mục | Thường được hỗ trợ | Thường không được phép với thư mục thông thường |
| Mức độ phù hợp | Con trỏ release, lối tắt tệp/thư mục | Hai tên cho cùng dữ liệu trên filesystem |

**Hard link không phải một bản sao lưu độc lập.** Ghi thay đổi nội dung qua một trong các tên có thể làm thay đổi dữ liệu được quan sát qua tên còn lại vì chúng cùng tham chiếu inode. Các thao tác thay thế tệp bằng cách tạo inode mới có thể làm mối quan hệ về nội dung khác đi; không thiết kế quy trình backup chỉ dựa vào hard link mà không hiểu cơ chế ghi của ứng dụng.

Trước khi chọn hard link, cần xác nhận nguồn đã tồn tại, loại tệp phù hợp và hai đường dẫn nằm trên cùng filesystem. Với việc chọn bản phát hành hiện tại, symlink thường dễ hiểu hơn hard link.

## 8. Xóa tệp, thư mục hoặc liên kết bằng `state: absent`

`state: absent` yêu cầu đường dẫn **không còn tồn tại**:

~~~yaml
- name: Xóa symbolic link cũ
  ansible.builtin.file:
    path: /opt/example-app/old-current
    state: absent
  become: true
~~~

Nếu đường dẫn là symlink, thao tác xóa link, không nên hiểu là yêu cầu xóa cả cây thư mục được link trỏ tới. Tuy nhiên, với một **thư mục thật**, `state: absent` có thể xóa luôn **tất cả nội dung bên dưới**:

~~~yaml
- name: Xóa thư mục thử nghiệm không còn sử dụng
  ansible.builtin.file:
    path: /var/tmp/example-app-obsolete
    state: absent
  become: true
~~~

**Đây là thao tác có rủi ro mất dữ liệu.** Chỉ sử dụng với đường dẫn đã được kiểm soát, không chứa dữ liệu người dùng quan trọng và đã xác nhận phạm vi. Trước khi đưa vào role production, cần xem xét chính sách lưu trữ và backup.

Một số biện pháp phòng ngừa:

1. Đặt đường dẫn xóa bằng biến tên rõ ràng, nhưng không tin tưởng mù quáng dữ liệu được truyền từ bên ngoài.
2. Kiểm tra biến đầu vào bằng `ansible.builtin.assert`; không cho phép đường dẫn rỗng, `/`, thư mục cha quan trọng hoặc đường dẫn nằm ngoài vùng đã phê duyệt.
3. Kiểm tra host đang được play chọn bằng `--list-hosts` và thử trên một host bằng `--limit`.
4. Dùng `--check --diff` để quan sát kế hoạch trong giới hạn hỗ trợ của module; **không coi check mode là bảo đảm tuyệt đối về an toàn**.
5. Xóa tệp hoặc thư mục chỉ khi vòng đời tài nguyên và quyền sở hữu của role đã được xác định rõ.

Không nên dùng `force: true` hoặc `recurse: true` theo thói quen để “làm cho xóa chắc chắn”: `state: absent` đã có semantics riêng; điều quan trọng là **đúng đường dẫn và đúng host**.

## 9. Ví dụ thực hành hoàn chỉnh trên localhost

Bài thực hành dưới đây tạo **chỉ các mục nằm trong một thư mục học tập** trên control node, không yêu cầu SSH hay quyền root. Nó cho thấy sự khác nhau giữa tạo directory, touch, file, symlink và hard link; đồng thời minh họa cách kiểm tra trước khi tạo link.

### 9.1. Thư mục bài tập và playbook

Tạo tệp `file-lab.yml`:

~~~yaml
---
- name: Thực hành file module tại localhost
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    lab_root: "{{ playbook_dir }}/file-lab"
    config_path: "{{ lab_root }}/config/app.conf"

  tasks:
    - name: Tạo thư mục gốc bài tập
      ansible.builtin.file:
        path: "{{ lab_root }}"
        state: directory
        mode: '0750'

    - name: Tạo thư mục chứa cấu hình
      ansible.builtin.file:
        path: "{{ lab_root }}/config"
        state: directory
        mode: '0750'

    - name: Kiểm tra tệp cấu hình đã có hay chưa
      ansible.builtin.stat:
        path: "{{ config_path }}"
      register: config_before

    - name: Chỉ tạo tệp cấu hình rỗng ở lần đầu
      ansible.builtin.file:
        path: "{{ config_path }}"
        state: touch
        mode: '0640'
      when: not config_before.stat.exists

    - name: Chuẩn hóa quyền tệp cấu hình
      ansible.builtin.file:
        path: "{{ config_path }}"
        state: file
        mode: '0640'

    - name: Tạo symbolic link tới tệp cấu hình
      ansible.builtin.file:
        src: "{{ config_path }}"
        dest: "{{ lab_root }}/current.conf"
        state: link

    - name: Tạo hard link trong cùng thư mục bài tập
      ansible.builtin.file:
        src: "{{ config_path }}"
        dest: "{{ lab_root }}/alias.conf"
        state: hard

    - name: Xem loại đường dẫn của current.conf
      ansible.builtin.stat:
        path: "{{ lab_root }}/current.conf"
        follow: false
      register: current_info

    - name: Thông báo kết quả kiểm tra symlink
      ansible.builtin.debug:
        msg: "current.conf là symlink: {{ current_info.stat.islnk | default(false) }}"
~~~

Ở đây `playbook_dir` trỏ tới thư mục chứa playbook trên control node. Vì play dùng `connection: local` và `hosts: localhost`, tất cả các đường dẫn được tạo **ở máy chạy Ansible**, bên dưới thư mục `file-lab/` của bài tập.

Các task được viết theo thứ tự phụ thuộc:

1. Tạo thư mục gốc và thư mục `config`.
2. Dùng `stat` xác định tệp cấu hình đã có hay chưa.
3. Dùng `touch` **chỉ khi cần tạo mới**, tránh cập nhật timestamp ở mỗi lần chạy.
4. Dùng `state: file` chuẩn hóa quyền cho cả tệp mới và tệp đã có.
5. Tạo symbolic link và hard link tới một tệp đã tồn tại.
6. Kiểm tra symlink bằng `stat follow: false`; không tự đi theo liên kết khi xác định kiểu đường dẫn.

### 9.2. Lệnh chạy và quan sát

Từ thư mục chứa `file-lab.yml`:

~~~bash
# Chạy thử cú pháp trước
ansible-playbook -i 'localhost,' file-lab.yml --syntax-check

# Thực thi bài tập an toàn trong thư mục file-lab/
ansible-playbook -i 'localhost,' -c local file-lab.yml

# Quan sát kết quả trên filesystem local
ls -la file-lab
ls -la file-lab/config

# Chạy lại để so sánh changed/ok
ansible-playbook -i 'localhost,' -c local file-lab.yml
~~~

Thư mục kết quả về mặt ý nghĩa:

~~~text
file-lab/
├── config/
│   └── app.conf
├── current.conf -> .../file-lab/config/app.conf
└── alias.conf
~~~

`current.conf` là symlink; `alias.conf` là hard link tới cùng dữ liệu với `config/app.conf`. Đường dẫn đầy đủ mà lệnh `ls` hiển thị tùy vị trí thực tế của `playbook_dir`.

Nếu cấu trúc đã đúng, lần chạy tiếp theo thường báo `ok` cho các task quản lý trạng thái, còn task tạo mới bằng `touch` sẽ được bỏ qua do `stat.exists` là true. Kết quả của `stat` và `debug` là dữ liệu quan sát, không phải thay đổi tệp.

### 9.3. `--check --diff` và lưu ý khi task có phụ thuộc

Sau khi đã tạo cấu trúc bài tập:

~~~bash
ansible-playbook -i 'localhost,' -c local file-lab.yml --check --diff
~~~

Module `file` hỗ trợ kiểm tra dự đoán ở mức phù hợp; `--diff` có thể hiển thị thay đổi thuộc tính. Tuy nhiên, nếu chạy **check mode trên một thư mục chưa tồn tại**, task tạo thư mục chỉ mô phỏng thay đổi, không tạo thật; task tiếp theo cần thư mục hoặc tệp thật có thể gặp lỗi hoặc cho kết quả khác. Do đó, không nên hiểu “`--check` thành công trên playbook có nhiều task phụ thuộc” là bằng chứng chắc chắn tất cả task sẽ chạy thật thành công.

### 9.4. Dọn bài tập có kiểm soát

Khi không còn cần thư mục thử nghiệm, có thể dùng một playbook dọn riêng chỉ nhắm tới thư mục bài tập:

~~~yaml
---
- name: Dọn dữ liệu bài tập local
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Xóa đúng thư mục file-lab trong dự án
      ansible.builtin.file:
        path: "{{ playbook_dir }}/file-lab"
        state: absent
~~~

Chỉ chạy phần dọn sau khi xác nhận đường dẫn `file-lab` thực sự thuộc khu vực thực hành và không chứa dữ liệu cần giữ lại. Không thay `path` thành một thư mục hệ thống hoặc thư mục dữ liệu chung.

## 10. Quản lý quyền theo môi trường, role và biến Jinja2

Khi chuyển bài tập sang hệ thống có nhiều máy, nên đặt các thông số cần tùy chỉnh vào role defaults hoặc inventory vars thay vì ghi cứng mọi đường dẫn:

~~~yaml
# roles/example_app/defaults/main.yml
example_app_root: /opt/example-app
example_app_owner: example
example_app_group: example
example_app_dir_mode: '0750'
example_app_config_mode: '0640'
~~~

Task trong role:

~~~yaml
- name: Tạo thư mục cấu hình ứng dụng
  ansible.builtin.file:
    path: "{{ example_app_root }}/config"
    state: directory
    owner: "{{ example_app_owner }}"
    group: "{{ example_app_group }}"
    mode: "{{ example_app_dir_mode }}"
  become: true
~~~

Có thể đặt giá trị khác cho môi trường staging hoặc production qua `group_vars` hoặc tham số role. Ví dụ staging dùng thư mục `/srv/staging/example-app`; production dùng `/opt/example-app`. Khi đó **cùng một role** có thể chạy trên nhiều host và giữ ý định nhất quán, miễn biến được kiểm soát và quyền đã được chuẩn bị.

**Không áp dụng biến đường dẫn thiếu xác minh cho một task `state: absent`.** Biến linh hoạt làm role tái sử dụng tốt hơn nhưng cũng làm tăng rủi ro khi một giá trị sai bị dùng làm đường dẫn xóa hoặc thay thế symlink.

Với mật khẩu, khóa hoặc tệp chứa bí mật, cần kết hợp Ansible Vault hoặc kho bí mật phù hợp; đặt `mode: '0600'` chỉ là một lớp bảo vệ quyền truy cập tệp trên hệ điều hành, không thay thế mã hóa dữ liệu khi lưu trữ.

## 11. Các tùy chọn nâng cao cần hiểu đúng

### 11.1. `follow` khi đường dẫn đi qua symlink

`follow` ảnh hưởng cách module xử lý tham chiếu symlink trong những trường hợp liên quan tới đường dẫn và metadata. Khi mục tiêu là đổi quyền của **tệp thật**, hãy quản lý rõ đường dẫn tới tệp đó. Khi mục tiêu là thay đổi **bản thân symlink**, hãy kiểm tra chính xác trạng thái và khả năng hỗ trợ của filesystem/OS; không giả định permission của link và đích tương đương.

### 11.2. `attributes` và cờ filesystem

Trên những hệ thống có hỗ trợ, `attributes` có thể quản lý một số thuộc tính bổ sung của tệp (ví dụ immutable). Những cờ này khác với `mode`; có cờ khiến tệp khó thay đổi hoặc xóa trong các bước triển khai sau. Chỉ dùng khi hiểu cơ chế filesystem, quyền cần thiết và thứ tự task khôi phục thuộc tính.

### 11.3. Thuộc tính SELinux

Một số môi trường Linux bật SELinux và yêu cầu thêm ngữ cảnh như `seuser`, `serole`, `setype`, `selevel`. Mode Unix đúng **chưa chắc** đủ để tiến trình truy cập tệp nếu policy SELinux chặn. Đừng đặt cùng một `setype` cho mọi thư mục chỉ để “hết lỗi permission”; cần chọn context phù hợp policy và cách triển khai của ứng dụng.

### 11.4. Kiểm tra quyền sau khi thay đổi

`ansible.builtin.stat` giúp quan sát các thuộc tính tệp hoặc symlink:

~~~yaml
- name: Đọc trạng thái một tệp cấu hình
  ansible.builtin.stat:
    path: /etc/example-app/app.conf
  register: app_config_stat

- name: Hiển thị thông tin khi tệp tồn tại
  ansible.builtin.debug:
    msg:
      owner: "{{ app_config_stat.stat.pw_name | default('không xác định') }}"
      group: "{{ app_config_stat.stat.gr_name | default('không xác định') }}"
      mode: "{{ app_config_stat.stat.mode | default('không xác định') }}"
  when: app_config_stat.stat.exists
~~~

Các thuộc tính khả dụng có thể phụ thuộc hệ điều hành, quyền truy cập và kiểu đường dẫn. Module `stat` chỉ **quan sát**; không thay đổi permission của tệp.

## 12. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
|---|---|---|
| `state: file` không tạo tệp mới | `file` chỉ điều chỉnh thuộc tính tệp đã tồn tại | Dùng `touch` khi cần tệp rỗng; dùng `copy`/`template` khi cần nội dung |
| Task tạo thư mục báo `Permission denied` | Tài khoản kết nối không có quyền ghi vào thư mục cha | Xem `become`, quyền và chính sách filesystem |
| `owner` hoặc `group` không hợp lệ | User/group không tồn tại trên máy đích | Tạo trước và kiểm tra tên trên đúng host |
| Tệp vô tình có quyền thực thi | Áp `0755` cho cả tệp thay vì thư mục | Dùng `0644`/`0640` cho tệp theo nhu cầu, rà soát `recurse` |
| Mỗi lần chạy `touch` đều báo `changed` | Timestamp được cập nhật | Chỉ touch khi chưa tồn tại hoặc thiết kế lại cách tạo tệp |
| Symlink trỏ sai chỗ | Nhầm `src` tương đối với đường dẫn tính từ control node | Tính đường dẫn tương đối từ thư mục chứa link |
| Symlink đứt | Đích chưa tồn tại hoặc đã bị di chuyển | Kiểm tra release trước khi chuyển link, không lạm dụng `force` |
| Hard link thất bại | Khác filesystem, source không tồn tại hoặc loại đối tượng không hỗ trợ | Kiểm tra `src` và vị trí hai đường dẫn |
| Tệp cấu hình rỗng sau task | Chỉ dùng `file`/`touch`, chưa có module ghi nội dung | Dùng `copy` hoặc `template` |
| Xóa nhầm cả thư mục | `state: absent` trỏ vào thư mục thật quá rộng | Rà soát đường dẫn, giới hạn host, kiểm soát biến và backup |
| Quyền Unix đúng nhưng ứng dụng vẫn bị từ chối | SELinux, ACL hoặc chính sách ứng dụng | Kiểm tra cả context và cơ chế phân quyền liên quan |
| Check mode báo lỗi vì thiếu thư mục | Task trước chỉ mô phỏng tạo đường dẫn | Hiểu phụ thuộc giữa task, thử trong sandbox phù hợp |

### Quy trình kiểm tra trước khi chạy trên nhiều host

~~~bash
# Xác định nhóm/host mà inventory cung cấp
ansible-inventory -i inventory.yml --graph

# Kiểm tra cú pháp playbook
ansible-playbook -i inventory.yml site.yml --syntax-check

# Xác nhận host thực sự được play chọn
ansible-playbook -i inventory.yml site.yml --list-hosts

# Kiểm tra dự đoán trên một host có sẵn dữ liệu/điều kiện thích hợp
ansible-playbook -i inventory.yml site.yml \
  --limit web01 --check --diff

# Chạy thật sau khi xác minh phạm vi và quyền
ansible-playbook -i inventory.yml site.yml --limit web01
~~~

`--check` và `--diff` hữu ích nhưng có giới hạn; kiểm tra tên host, đường dẫn tuyệt đối, biến `owner`/`group`/`mode` và tác động của `absent` vẫn là trách nhiệm của người vận hành. Với tệp nhạy cảm, phải cân nhắc bảo mật đầu ra diff và log.

## 13. Bài tập tự luyện và tự giải thích

Dùng playbook `file-lab.yml` ở mục 9 để kiểm tra từng hành vi:

1. Chạy lần đầu, xác nhận thư mục `file-lab/config` có mode `0750` và tệp `app.conf` có mode `0640`.
2. Chạy lần hai, quan sát task `touch` được skip nếu tệp vẫn tồn tại; giải thích vì sao cách này ít báo `changed` hơn touch vô điều kiện.
3. Xem `current.conf` bằng `ls -l`; xác nhận nó là symbolic link tới tệp cấu hình.
4. So sánh inode của `config/app.conf` và `alias.conf` bằng `ls -li` trên filesystem hỗ trợ; giải thích vì sao hard link không phải bản sao nội dung độc lập.
5. Đổi mode của `app.conf` bằng một thao tác có kiểm soát, chạy lại playbook và xác nhận Ansible đưa quyền về `0640`.
6. Tạm đổi `src` của symlink thành một đường dẫn không tồn tại và quan sát hành vi; khôi phục link trước khi tiếp tục. Không dùng `force` chỉ để bỏ qua lỗi.
7. Chạy `--check --diff` trên cây thư mục đã được tạo rồi so với lần chạy thật.
8. Thử xóa riêng `current.conf` bằng `state: absent`, kiểm tra tệp `config/app.conf` vẫn còn; sau đó chạy lại playbook để khôi phục symlink.
9. Khi hoàn tất, dùng playbook dọn riêng ở mục 9.4 và xác nhận đường dẫn xóa chỉ nằm trong thư mục thực hành.

Ghi nhớ bản chất của `ansible.builtin.file`: **nó quản lý trạng thái và metadata của đường dẫn trên host thực thi task**, không phải trình soạn nội dung cấu hình. Chọn đúng `state`, thiết lập quyền tối thiểu cần thiết, phân biệt symlink với hard link và kiểm tra kỹ tác động xóa/đệ quy sẽ giúp playbook và role duy trì filesystem nhất quán, có thể chạy lại và an toàn hơn khi triển khai trên nhiều máy.
