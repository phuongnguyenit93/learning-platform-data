# Phân biệt module chuyên dụng, `command`, `shell` và `raw` trong Ansible

## 1. Cùng một công việc, nhiều cách thực thi

Ansible giúp quản lý cấu hình nhiều máy bằng inventory, kết nối, playbook, module, biến và template Jinja2. Ngoài playbook, người vận hành có thể thực hiện **lệnh ad hoc** để kiểm tra nhanh hoặc xử lý một tác vụ nhỏ trên các host đã chọn. Một quyết định quan trọng là chọn **module nào** để chạy trên máy đích.

Ví dụ cần bảo đảm Nginx đã được cài đặt. Có thể chạy `apt-get install nginx` thông qua `shell`, nhưng Ansible đã có `ansible.builtin.apt` để diễn đạt trạng thái mong muốn của package. Tương tự, kiểm tra `uptime` thường chỉ cần `command`; lệnh nối nhiều chương trình bằng pipe có thể cần `shell`; còn một máy Linux mới tạo chưa có Python có thể cần `raw` trong bước bootstrap.

Bốn lựa chọn cần phân biệt:

- **Module chuyên dụng:** module thiết kế cho một loại tài nguyên hoặc thao tác, ví dụ `apt`, `dnf`, `package`, `service`, `file`, `user`, `copy`.
- **`ansible.builtin.command`:** chạy một chương trình với các đối số, **không thông qua shell** trên máy đích.
- **`ansible.builtin.shell`:** chạy chuỗi lệnh qua shell trên máy đích, cho phép dùng pipe, redirect, toán tử shell và cú pháp mở rộng của shell đó.
- **`ansible.builtin.raw`:** chuyển lệnh trực tiếp qua connection plugin, không yêu cầu Python trên managed node để thực thi chính tác vụ; thường dùng khi khởi tạo máy hoặc xử lý hệ thống chưa thể chạy module Python.

Điểm cần nhớ là **có thể thực hiện được** không có nghĩa là **phù hợp nhất**. Lựa chọn ảnh hưởng trực tiếp đến tính lặp lại an toàn (*idempotence*), thông tin `changed`, chế độ kiểm tra trước thay đổi, khả năng tái sử dụng và độ an toàn của lệnh.

## 2. Cú pháp lệnh ad hoc và phạm vi tác động

Một lệnh ad hoc thường có dạng:

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.command \
  -a 'uptime'
~~~

Ý nghĩa:

| Thành phần | Chức năng |
|---|---|
| `ansible` | Chạy tác vụ ad hoc trên các host phù hợp |
| `-i inventory.ini` | Chọn inventory chứa host, nhóm và biến kết nối |
| `'web'` | Host pattern: tập máy mục tiêu được chọn từ inventory |
| `-m ansible.builtin.command` | Chọn module thực thi; dùng FQCN để tránh nhầm tên module |
| `-a 'uptime'` | Đưa tham số hoặc nội dung lệnh vào module |
| `--limit 'web01.example.internal'` | Giới hạn thêm tập host trong pattern đã chọn |
| `-b` hoặc `--become` | Yêu cầu nâng quyền cho tác vụ nếu cần và nếu tài khoản được phép |
| `--check` | Đề nghị mô phỏng thay đổi; mức hỗ trợ phụ thuộc module |
| `--diff` | Yêu cầu hiển thị khác biệt nếu module hỗ trợ |

Trước khi thao tác trên nhiều máy, hãy xem host thực tế sẽ được chọn:

~~~bash
ansible -i inventory.ini 'web' \
  --limit 'web01.example.internal' \
  --list-hosts
~~~

**`--limit` chỉ lọc host do Ansible chọn**. Với các module thao tác qua API hoặc với lệnh có tác động bên ngoài, phạm vi tác động thực tế vẫn cần được đánh giá riêng. Khi chạy qua SSH, cũng phải xác minh SSH host key và quyền của tài khoản kết nối theo quy trình quản trị.

Trong các ví dụ bên dưới, giả sử inventory đã có nhóm `web`; máy đích là Linux và control node đã cấu hình SSH hợp lệ. Một số lệnh thay đổi hệ thống chỉ nên thử trên môi trường kiểm thử được phép và đã xác minh host đích.

## 3. Bảng so sánh nhanh

| Tiêu chí | Module chuyên dụng | `command` | `shell` | `raw` |
|---|---|---|---|---|
| Mục đích | Quản lý tài nguyên bằng tham số có ý nghĩa nghiệp vụ | Chạy một chương trình và đối số | Chạy chuỗi lệnh có cú pháp shell | Gửi lệnh thô qua connection plugin |
| Dùng shell trên máy đích? | Tùy cách module được xây dựng; người dùng không cần ghép chuỗi shell thông thường | **Không** | **Có**, mặc định là `/bin/sh` trên hệ thống POSIX | Thường thực thi qua shell của kết nối SSH |
| Pipe, redirect, `&&`, glob từ shell | Không dùng theo cách truyền một chuỗi lệnh | Không được shell diễn giải | Được shell diễn giải | Có thể dùng theo shell/connection đang sử dụng |
| Cần Python trên Linux managed node? | Phần lớn module Python cần; tùy module | Có, để chạy module `command` | Có, để chạy module `shell` | **Không cần cho chính lệnh `raw`** |
| Idempotence | Thường được thiết kế để quản lý trạng thái, tùy module/tham số | Người viết phải thiết kế, có `creates`/`removes` hỗ trợ một số trường hợp | Người viết phải thiết kế, có `creates`/`removes` hỗ trợ một số trường hợp | Người viết phải tự kiểm soát điều kiện |
| Dấu `changed` | Thường dựa trên việc tài nguyên thực sự thay đổi | Thường báo changed khi lệnh chạy, trừ khi đặt điều kiện | Thường báo changed khi lệnh chạy, trừ khi đặt điều kiện | Thường báo changed khi lệnh chạy; cần tự điều chỉnh nếu chỉ đọc |
| Check mode | Tùy module; nhiều module chuyên dụng hỗ trợ | **Hỗ trợ một phần** khi có `creates`/`removes` | **Hỗ trợ một phần** khi có `creates`/`removes` | Không hỗ trợ check mode theo cơ chế module thông thường |
| Khả năng dùng lâu dài | Thường là lựa chọn đầu tiên để quản lý cấu hình | Phù hợp thao tác đọc, kiểm tra hoặc lệnh không có module tương ứng | Khi bắt buộc cần cú pháp shell | Bootstrap và chẩn đoán hệ thống tối thiểu |

Không nên hiểu rằng module chuyên dụng luôn bảo đảm an toàn 100%, hoặc mọi lệnh `command`/`shell` đều làm phát sinh thay đổi. Hành vi thực tế phụ thuộc tác vụ được chọn, tham số và việc người viết xác định đúng trạng thái thay đổi.

## 4. Ưu tiên module chuyên dụng khi có thể diễn đạt trạng thái mong muốn

### 4.1. Cài đặt package

Với máy Ubuntu/Debian, dùng module `apt`:

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present' \
  --become
~~~

Ở đây, `state=present` diễn đạt mục tiêu **Nginx phải được cài**. Khi chạy lại trên hệ thống đã thỏa mãn, module thường không cài lại package và có thể trả `changed=false`. Ví dụ giả định tài khoản điều khiển có quyền nâng lên root và máy đích có trình quản lý package phù hợp.

So với:

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.shell \
  -a 'apt-get install -y nginx' \
  --become
~~~

lệnh `apt-get` có thể tự tránh cài lại package, nhưng **module `shell` không biết mục tiêu nghiệp vụ “package đã hiện diện”**; thông thường nó báo tác vụ thay đổi nếu lệnh thực thi thành công. Module chuyên dụng có thể cung cấp cách kiểm tra trạng thái và ý nghĩa kết quả rõ hơn.

Đối với môi trường sử dụng nhiều bản phân phối, có thể cân nhắc `ansible.builtin.package` để quản lý gói phổ biến ở mức tổng quát, hoặc chọn `dnf`/`apt` khi cần tính năng riêng của trình quản lý package. Không có một lệnh cài gói duy nhất tương thích mọi hệ điều hành.

### 4.2. Bảo đảm dịch vụ đang chạy

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.service \
  -a 'name=nginx state=started enabled=yes' \
  --become
~~~

`state=started` biểu thị trạng thái dịch vụ cần đang chạy, còn `enabled=yes` yêu cầu dịch vụ bật khi khởi động nếu hệ thống quản lý dịch vụ hỗ trợ. Cách mô tả này rõ hơn việc gọi `systemctl start nginx` bằng shell trên mọi máy; đồng thời tránh phụ thuộc trực tiếp vào một lệnh quản lý dịch vụ cụ thể.

### 4.3. Quản lý file và quyền truy cập

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.file \
  -a 'path=/opt/myapp state=directory owner=root group=root mode=0755' \
  --become
~~~

Module `file` có thể bảo đảm thư mục tồn tại và thuộc đúng chủ sở hữu/quyền. Đối với nội dung file cấu hình, dùng `copy` hoặc `template` trong playbook sẽ phù hợp hơn việc nối nội dung bằng `echo ... >> file`. Lệnh nối thêm có thể tạo bản ghi trùng nếu chạy lặp lại, còn module chuyên dụng có thể so sánh trạng thái rồi thay đổi khi cần.

**Nguyên tắc lựa chọn:** Nếu yêu cầu là “bảo đảm package/file/user/service ở trạng thái X”, hãy tìm module có thể mô tả trạng thái ấy trước. Module thường mang lại khả năng kiểm tra, báo thay đổi và tái sử dụng tốt hơn so với lệnh shell tự viết.

## 5. `ansible.builtin.command`: chạy chương trình mà không dùng shell

`command` thực thi chương trình trực tiếp với đối số. Nó phù hợp cho các lệnh như `uptime`, `id`, `uname` hoặc chương trình quản trị có CLI rõ ràng và không cần các cú pháp shell.

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.command \
  -a 'uname -r'
~~~

Ví dụ khác:

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.command \
  -a 'id -un' \
  --limit web01.example.internal
~~~

### 5.1. Những cú pháp không hoạt động như khi gõ vào Bash

Vì không qua shell, `command` **không xử lý các toán tử shell**:

| Chuỗi được đưa vào `command` | Điều người viết dễ nhầm | Thực tế |
|---|---|---|
| `cat /var/log/app.log \| tail -n 10` | Có pipe giữa hai chương trình | Ký tự `\|` và các từ phía sau không tạo pipeline shell |
| `echo hello > /tmp/out.txt` | Nội dung được chuyển hướng vào file | Ký tự `>` không được shell dùng để ghi file |
| `touch /tmp/a && touch /tmp/b` | Hai chương trình chạy nối tiếp | `&&` không được shell diễn giải thành toán tử |
| `ls /var/log/*.log` | Wildcard được shell mở rộng | Globbing bằng shell không diễn ra theo cách này |

**Không dùng `command` để thử một pipeline rồi suy ra SSH/Ansible bị lỗi**. Nếu mục tiêu là đọc file, chạy công cụ chuyên dụng hoặc mô tả một trạng thái, hãy chọn cách không cần pipeline nếu có thể. Nếu thực sự cần shell syntax thì chuyển sang `shell` và kiểm soát đầu vào.

### 5.2. Dùng `argv` trong playbook để truyền đối số rõ ràng

Khi đối số chứa khoảng trắng hoặc ký tự đặc biệt, dùng dạng `argv` giúp tránh sự nhập nhằng của chuỗi free-form:

~~~yaml
---
- name: Kiểm tra file bằng command
  hosts: web
  gather_facts: false
  tasks:
    - name: Đọc thông tin file cấu hình
      ansible.builtin.command:
        argv:
          - /usr/bin/stat
          - --format=%n (%s bytes)
          - /etc/nginx/nginx.conf
      register: file_stat
      changed_when: false

    - name: Hiển thị kết quả
      ansible.builtin.debug:
        var: file_stat.stdout
~~~

Trong ví dụ này, chuỗi `--format=%n (%s bytes)` được giữ như **một đối số**. `changed_when: false` phù hợp vì `stat` chỉ đọc thông tin; nếu chương trình thất bại, task vẫn báo lỗi trừ khi tác giả chủ động thay đổi điều kiện thất bại.

### 5.3. Tính idempotent của `command` không tự xuất hiện

Nếu chạy một công cụ khởi tạo có tác dụng phụ nhiều lần, mỗi lần chạy có thể lặp lại thao tác. Trong playbook, hai tham số thường hữu ích là:

- `creates`: bỏ qua lệnh khi một đường dẫn (hoặc glob phù hợp) **đã tồn tại**.
- `removes`: chỉ chạy lệnh khi một đường dẫn (hoặc glob phù hợp) **đang tồn tại**.

Ví dụ:

~~~yaml
- name: Khởi tạo ứng dụng một lần
  ansible.builtin.command:
    argv:
      - /usr/local/bin/app-init
      - --output
      - /var/lib/myapp/initialized
    creates: /var/lib/myapp/initialized
~~~

Ví dụ giả định chương trình `app-init` tồn tại và **thực sự tạo** file `/var/lib/myapp/initialized` khi thành công. Nếu công cụ không tạo file này thì điều kiện `creates` không thể ngăn chạy lại. Lệnh và đường dẫn chỉ có tính minh họa, không phải công cụ mặc định của Ansible.

## 6. `ansible.builtin.shell`: khi thật sự cần cú pháp shell

Module `shell` chạy chuỗi lệnh trong shell của managed node (thường là `/bin/sh` trên máy POSIX). Nó phù hợp với pipeline, redirect, biến môi trường hoặc tính năng shell mà một chương trình đơn lẻ không đáp ứng.

Ví dụ kiểm tra các dòng log mới nhất của Nginx:

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.shell \
  -a 'journalctl -u nginx --no-pager -n 100 | tail -n 20' \
  --limit web01.example.internal
~~~

Tại đây dấu `|` thật sự tạo pipeline. Ví dụ giả định máy đích dùng systemd/journald và tài khoản SSH có quyền đọc các log tương ứng. Nếu chỉ cần 20 dòng log gần nhất, có thể dùng trực tiếp `journalctl -n 20` qua `command` và không cần shell.

### 6.1. Hai rủi ro phổ biến

**Rủi ro 1 — Chạy lại và báo changed:** `shell` không tự phân biệt lệnh chỉ đọc với lệnh gây thay đổi. Cách khai báo trong playbook nên phản ánh đúng ý nghĩa:

~~~yaml
- name: Đọc thông tin dung lượng đĩa
  ansible.builtin.shell: "df -h / | tail -n 1"
  register: disk_usage
  changed_when: false
~~~

`changed_when: false` **chỉ điều chỉnh báo cáo của Ansible**, không ngăn một lệnh thực sự sửa dữ liệu. Chỉ dùng khi biết chắc tác vụ là thao tác đọc.

**Rủi ro 2 — Shell injection:** Nếu xây chuỗi shell bằng biến chứa dữ liệu không tin cậy, nội dung như dấu nháy hoặc toán tử shell có thể bị diễn giải thành lệnh ngoài ý muốn. Khi phải đưa biến vào lệnh shell, sử dụng bộ lọc `quote` theo đúng kiểu shell đích:

~~~yaml
- name: Tìm chuỗi văn bản cố định trong log
  ansible.builtin.shell: >-
    grep -F -- {{ search_text | quote }} {{ log_file | quote }}
  register: grep_result
  changed_when: false
~~~

Ví dụ chỉ phù hợp khi `search_text`, `log_file` đã được xác định hợp lệ và môi trường dùng POSIX shell. `grep` trả exit code 1 khi không tìm thấy, nên task mặc định sẽ bị Ansible coi là thất bại; cần thiết kế `failed_when` dựa trên yêu cầu nghiệp vụ nếu “không có kết quả” được chấp nhận. Việc quote giảm rủi ro diễn giải cú pháp shell, nhưng không thay thế kiểm soát quyền truy cập và xác thực đầu vào.

Nếu không cần shell syntax, `command` với `argv` là lựa chọn dễ kiểm soát đối số hơn.

### 6.2. Khi pipeline làm che lỗi của lệnh đầu

Trong nhiều POSIX shell, exit code của pipeline mặc định là trạng thái của lệnh cuối. Ví dụ:

~~~bash
false | cat
~~~

có thể trả thành công vì `cat` thành công, dù lệnh đầu `false` đã lỗi. Khi cần phát hiện lỗi ở bất kỳ thành phần nào, shell hỗ trợ `pipefail` như Bash có thể được chọn rõ trong playbook:

~~~yaml
- name: Kiểm tra pipeline bằng Bash
  ansible.builtin.shell: |
    set -o pipefail
    journalctl -u nginx --no-pager -n 100 | tail -n 20
  args:
    executable: /bin/bash
  changed_when: false
~~~

Điều này đòi hỏi `/bin/bash` tồn tại trên máy đích; không giả định `/bin/sh` luôn hỗ trợ `pipefail`. Khi chỉ cần một chương trình, ưu tiên chạy thẳng bằng `command` để bớt phụ thuộc vào shell.

## 7. `ansible.builtin.raw`: bootstrap máy chưa có Python

Nhiều module của Ansible cần Python trên managed node để giải mã và chạy mã module. `raw` là một trong những cách thực thi lệnh **không yêu cầu Python trên máy đích** cho chính tác vụ đó. Nó hữu ích ở giai đoạn chuẩn bị hệ thống mới hoặc môi trường tối giản.

Ví dụ kiểm tra Python qua SSH:

~~~bash
ansible -i inventory.ini 'bootstrap' \
  -m ansible.builtin.raw \
  -a 'command -v python3 || echo python3_missing'
~~~

Lệnh này dựa vào shell và tiện ích trên managed node. `raw` **không tự trở thành câu lệnh an toàn hơn `shell`**: nó vẫn có thể thực hiện các thao tác nguy hiểm, phụ thuộc shell/connection và cần xác minh quyền, nguồn lệnh, host đích.

Giả sử máy chạy Ubuntu/Debian và quản trị viên được phép cài Python, một lệnh bootstrap minh họa là:

~~~bash
ansible -i inventory.ini 'bootstrap' \
  --limit 'bootstrap01.example.internal' \
  -b \
  -m ansible.builtin.raw \
  -a 'apt-get update && apt-get install -y python3'
~~~

Lệnh trên **có thay đổi hệ thống**, không phải thao tác thăm dò. Nó chỉ phù hợp sau khi xác nhận máy, phiên bản hệ điều hành, trình quản lý gói, quyền nâng cấp và kế hoạch triển khai. Có thể cần phương thức cài đặt khác ở các bản phân phối không dùng APT.

Sau khi Python sẵn sàng, kiểm tra module:

~~~bash
ansible -i inventory.ini 'bootstrap' \
  --limit 'bootstrap01.example.internal' \
  -m ansible.builtin.ping
~~~

`ansible.builtin.ping` là kiểm tra chạy module qua Ansible, **không phải ICMP ping**. Nếu kết nối được nhưng ping lỗi, có thể do Python, interpreter hoặc môi trường thực thi, không nhất thiết do mạng.

Các đặc điểm riêng cần nhớ:

- `raw` không cần Python để chạy chính lệnh, nhưng người vận hành vẫn cần kết nối và shell/command processor phù hợp với đích.
- `raw` không có bộ tham số trạng thái phong phú như module quản lý package/file.
- `raw` không cung cấp dự đoán thay đổi đáng tin cậy theo `--check` như các module chuyên dụng có hỗ trợ check mode.
- Với tác vụ chỉ đọc trong playbook, có thể khai báo `changed_when: false` để phản ánh đúng kết quả; **không dùng** cách này che một tác vụ thực sự thay đổi.
- Khi việc bootstrap đã xong, nên chuyển lại module chuyên dụng hoặc `command`/`shell` khi có lý do rõ ràng.

## 8. Bốn cách làm dưới góc nhìn idempotence và check mode

**Idempotence** nghĩa là áp dụng lại cùng mục tiêu không tạo thêm thay đổi không cần thiết khi hệ thống đã ở trạng thái mong muốn. Cần phân biệt đặc tính của **lệnh hệ điều hành** và khả năng **Ansible phát hiện/report thay đổi**.

Ví dụ:

| Yêu cầu | Lựa chọn phù hợp | Vì sao |
|---|---|---|
| Bảo đảm Nginx đã cài | `apt` hoặc `package` | Mô tả trạng thái package |
| Bảo đảm Nginx chạy | `service` / `systemd_service` | Mô tả trạng thái dịch vụ |
| Đọc kernel version | `command: uname -r` | Một chương trình, không cần shell |
| Xử lý pipeline log | `shell` khi không có giải pháp đơn giản hơn | Cần toán tử pipeline |
| Cài Python trên máy chưa chạy được module Python | `raw` | Bootstrap môi trường tối thiểu |
| Tạo thư mục đúng quyền | `file` | Trạng thái tồn tại, owner, group, mode |

### 8.1. `--check` không đồng nghĩa mọi module đều mô phỏng được

Ví dụ trước khi thay đổi package:

~~~bash
ansible -i inventory.ini 'web' \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present' \
  -b --check
~~~

Nhiều module chuyên dụng, trong đó có `apt` theo điều kiện môi trường phù hợp, hỗ trợ check mode để ước lượng thay đổi. Tuy nhiên, kết quả không bảo đảm môi trường vẫn giữ nguyên khi chạy thật, và một số tác vụ hoặc đối số có hạn chế riêng.

Đối với `command` và `shell`, Ansible có thể **dự đoán một phần** thông qua `creates`/`removes`. Nếu không cung cấp những điều kiện này, task thường được bỏ qua khi bật check mode. `raw` không có cơ chế check mode để mô phỏng lệnh như một module trạng thái; không nên lấy sự im lặng của nó trong dry run làm bằng chứng rằng lệnh bootstrap sẽ an toàn.

### 8.2. Điều chỉnh báo cáo thay đổi trong playbook

Một tác vụ chỉ đọc:

~~~yaml
- name: Kiểm tra user kết nối
  ansible.builtin.command: id -un
  register: user_output
  changed_when: false
~~~

Một tác vụ cần đánh dấu thay đổi dựa trên output của công cụ:

~~~yaml
- name: Chạy công cụ có kết quả cụ thể
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - reconcile
  register: reconcile_result
  changed_when: "'updated' in reconcile_result.stdout"
~~~

Ví dụ giả định chương trình `myappctl reconcile` tồn tại và ghi chữ `updated` **chỉ khi thật sự thay đổi tài nguyên**. Nếu tiêu chí output không đáng tin, không nên dùng nó để che trạng thái thực. Khi một lệnh có thể gây thay đổi, hãy đánh giá tính lặp lại an toàn của **chính chương trình** chứ không chỉ điều chỉnh `changed_when`.

## 9. Từ ad hoc sang playbook, roles và collections

Ad hoc tiện cho kiểm tra nhanh, nhưng khi một chuỗi lệnh cần áp dụng lặp lại cho nhiều host, việc đưa nó vào playbook giúp kiểm soát thứ tự, xử lý lỗi, biến và trạng thái tốt hơn.

Ví dụ kết hợp module chuyên dụng và `command`:

~~~yaml
---
- name: Bảo đảm Nginx đang chạy và đọc phiên bản
  hosts: web
  become: true
  tasks:
    - name: Cài Nginx
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Bật dịch vụ Nginx
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    - name: Kiểm tra phiên bản Nginx
      ansible.builtin.command:
        argv:
          - nginx
          - -v
      register: nginx_version
      changed_when: false

    - name: Hiển thị thông báo phiên bản
      ansible.builtin.debug:
        var: nginx_version.stderr
~~~

Lệnh `nginx -v` thường đưa thông tin phiên bản vào stderr, nên ví dụ hiển thị `nginx_version.stderr`. Playbook giả định máy đích hỗ trợ trình quản lý gói và dịch vụ tương ứng, có Python phù hợp và quyền nâng cấp. Nếu kiểm tra phiên bản không yêu cầu nâng quyền, có thể đặt `become: false` cho riêng task đó để giảm quyền cần thiết.

Khi số lượng playbook tăng, có thể tổ chức lại thành **roles**; **collections** chứa module, plugin và roles có thể tái sử dụng. Biến và template Jinja2 dùng để tùy chỉnh theo host/nhóm. Bí mật cần được bảo vệ bằng Ansible Vault hoặc secret manager phù hợp; không đặt mật khẩu trực tiếp trong chuỗi `shell` hoặc lệnh ad hoc dễ lọt vào lịch sử shell hay log.

### Chọn module theo khả năng kiểm soát trạng thái

Một quy trình quyết định thực tế:

~~~mermaid
flowchart TD
    A["Cần thực thi tác vụ trên managed node"] --> B{"Có module chuyên dụng<br/>mô tả đúng mục tiêu?"}
    B -->|"Có"| C["Ưu tiên module chuyên dụng"]
    B -->|"Không"| D{"Máy đích đã sẵn sàng<br/>chạy module Python?"}
    D -->|"Không"| E["Dùng raw cho bootstrap<br/>và kiểm tra điều kiện"]
    D -->|"Có"| F{"Có cần pipe, redirect<br/>hoặc cú pháp shell?"}
    F -->|"Không"| G["Dùng command<br/>ưu tiên argv khi phù hợp"]
    F -->|"Có"| H["Dùng shell<br/>quote dữ liệu đầu vào"]
    C --> I["Kiểm tra phạm vi, quyền,<br/>changed và check mode"]
    E --> I
    G --> I
    H --> I
~~~

Sơ đồ là quy tắc lựa chọn thông dụng, không thay thế việc xem tài liệu module và đặc điểm từng nền tảng.

## 10. An toàn khi chạy lệnh ad hoc trên nhiều máy

Vì một lệnh ad hoc dễ thao tác nhanh, nên cũng dễ chọn nhầm host hoặc quyền. Trước khi áp dụng thay đổi rộng, cần:

1. **Xem danh sách đích:** chạy `--list-hosts` với đúng inventory và pattern dự kiến.
2. **Giới hạn phạm vi:** thử trên host kiểm thử/canary bằng `--limit` trước khi mở rộng.
3. **Kiểm tra kết nối:** dùng `ansible.builtin.ping` khi máy có Python, hoặc `raw` có chủ đích để chẩn đoán môi trường tối thiểu.
4. **Ưu tiên module trạng thái:** khi công việc có module chuyên dụng, chọn module đó để dễ đánh giá thay đổi.
5. **Xem trước nếu hỗ trợ:** dùng `--check`, `--diff` và đọc ý nghĩa kết quả; không suy ra rằng mọi task đã được mô phỏng.
6. **Áp dụng quyền tối thiểu:** chỉ dùng `--become`/`become: true` cho tác vụ cần thiết.
7. **Bảo vệ dữ liệu nhạy cảm:** tránh đặt secret trong tham số dòng lệnh, output, lịch sử terminal; cân nhắc `no_log` và cơ chế quản lý bí mật trong playbook.
8. **Theo dõi kết quả từng host:** phân biệt `ok`, `changed`, `failed`, `unreachable` và điều tra host thất bại trước khi tiếp tục.

**Ví dụ kiểm tra hai bước** trước khi bảo đảm package đã cài:

~~~bash
ansible -i inventory.ini 'web' \
  --limit 'web01.example.internal' --list-hosts

ansible -i inventory.ini 'web' \
  --limit 'web01.example.internal' \
  -m ansible.builtin.apt \
  -a 'name=nginx state=present' \
  -b --check
~~~

Trong môi trường thực, cần xem kỹ kết quả chạy thử trước khi thực thi lệnh thay đổi thật; chạy check mode không cấp quyền thay đổi và không phải bảo đảm tính đúng đắn tuyệt đối.

## 11. Lỗi thường gặp và cách xác định nguyên nhân

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Dùng `command` với `|`, `>` hoặc `&&` không hoạt động như dự kiến | `command` không chạy qua shell | Dùng chương trình trực tiếp, hoặc `shell` khi thật sự cần cú pháp shell |
| Dùng `shell` nhưng nhận `Syntax error` | Mặc định có thể dùng `/bin/sh`, cú pháp viết riêng cho Bash | Chuyển về POSIX shell hoặc chọn `executable: /bin/bash` nếu máy có Bash |
| `command`/`shell` trả `changed` dù chỉ đọc | Module không tự suy ra tác vụ chỉ đọc | Khai báo `changed_when: false` trong playbook khi đúng bản chất |
| Chạy lại lệnh khởi tạo tạo dữ liệu trùng | Lệnh không idempotent | Ưu tiên module chuyên dụng hoặc dùng điều kiện như `creates` khi phù hợp |
| Chạy `command`/`shell` thất bại do Python | Python/interpreter trên managed node chưa sẵn sàng | Kiểm tra interpreter, bootstrap bằng `raw` hoặc provisioning phù hợp |
| `--check` bỏ qua task `command`/`shell` | Không có `creates`/`removes` để dự đoán | Xem xét cách diễn đạt thành module trạng thái hoặc thiết kế kiểm tra riêng |
| `raw` chạy được nhưng `ping` của Ansible lỗi | Kết nối hoạt động, nhưng Python hoặc môi trường chạy module còn thiếu | Cài đặt/cấu hình Python phù hợp rồi thử lại |
| Lệnh chạy với `-b` bị từ chối | Tài khoản không có sudo hoặc cần mật khẩu nâng quyền | Kiểm tra sudo policy; dùng `--ask-become-pass` nếu được phép |
| Lệnh trả mã lỗi ngoài dự kiến | Chương trình đích gặp lỗi hoặc tham số sai | Đọc `stdout`/`stderr`/`rc`; nếu là trạng thái hợp lệ, thiết kế `failed_when` rõ ràng |
| Không thấy host được xử lý | Sai inventory, pattern hoặc `--limit` không khớp | Kiểm tra `ansible-inventory --graph` và `--list-hosts` |

Lưu ý: chỉ dùng `-vvv` để chẩn đoán khi có quyền và đã cân nhắc nội dung log. Mức verbose cao có thể làm lộ chi tiết kết nối hoặc dữ liệu ứng dụng; không chia sẻ đầu ra có secret qua kênh công khai.

## 12. Bài tập vận dụng

Giả sử inventory có nhóm `web` gồm 10 máy Linux, một số máy mới chỉ có SSH và chưa cài Python. Hãy xác định module phù hợp:

1. Cần bảo đảm thư mục `/opt/app` tồn tại và thuộc user `deploy`, group `deploy` với mode `0755`. Dùng module nào và vì sao?
2. Cần đọc kernel version trên một host đã có Python, không cần pipe. Chọn `command` hay `shell`?
3. Cần xem 20 dòng cuối cùng của output sau khi lọc qua nhiều chương trình, và không có công cụ đơn lẻ tương đương. Chọn module nào? Nêu một rủi ro của pipeline.
4. Máy vừa tạo kết nối SSH được nhưng module `ping` báo lỗi thiếu Python. Cách bootstrap ban đầu là gì?
5. Lệnh đọc `id -un` trong playbook luôn báo `changed`. Cần chỉnh báo cáo trạng thái như thế nào?
6. Vì sao `--check` không thể được xem là bằng chứng an toàn đầy đủ đối với `raw` hoặc `shell` tùy ý?
7. Khi mục tiêu là “Nginx phải được cài và chạy”, vì sao `apt`/`service` thường phù hợp hơn lệnh shell gọi `apt-get` và `systemctl`?
8. Với một giá trị lấy từ biến, vì sao `command` dùng `argv` thường dễ kiểm soát hơn tự ghép thành lệnh `shell`? Nếu bắt buộc dùng shell cần chú ý điều gì?

**Gợi ý trả lời:**

1. `ansible.builtin.file` vì mô tả trực tiếp trạng thái và quyền của thư mục.
2. `ansible.builtin.command` vì chỉ chạy một chương trình, không cần shell.
3. `ansible.builtin.shell`; pipeline có thể che lỗi ở lệnh đầu nếu không kiểm soát exit code, và biến chưa quote có thể gây shell injection.
4. Xác minh kết nối/quyền rồi dùng `ansible.builtin.raw` có kiểm soát để cài Python theo hệ điều hành; sau đó kiểm tra lại bằng `ansible.builtin.ping`.
5. Dùng `changed_when: false` nếu lệnh chỉ đọc; trạng thái lỗi vẫn phải được giữ đúng.
6. Check mode phụ thuộc module và không mô phỏng tùy ý lệnh thô; phải xem tác động thực và kiểm soát đích.
7. Module chuyên dụng diễn đạt trạng thái mong muốn, kiểm tra trạng thái và báo thay đổi chính xác hơn trong nhiều trường hợp.
8. `argv` truyền đối số trực tiếp, không cần shell diễn giải; với `shell` cần quote/kiểm tra đầu vào, hạn chế quyền và tránh log bí mật.

**Ghi nhớ:** Bắt đầu bằng câu hỏi “Trạng thái mong muốn của tài nguyên là gì?”. Nếu có module chuyên dụng để diễn đạt trạng thái đó, ưu tiên sử dụng. Chọn `command` cho một chương trình không cần cú pháp shell, `shell` cho nhu cầu shell thực sự và `raw` khi phải bootstrap một hệ thống chưa sẵn sàng chạy module Python.
