# Kiểm soát sao lưu, thay thế nguyên tử và nguy cơ lộ nội dung qua diff

## 1. Mục tiêu và bối cảnh

Khi Ansible triển khai một file cấu hình trên nhiều máy, ba câu hỏi cần được trả lời trước khi chạy: **nếu file mới sai thì khôi phục từ đâu**, **tiến trình đang đọc file có thể thấy nội dung ghi dở hay không**, và **người xem log có thể đọc được nội dung bí mật trong phần khác biệt (diff) hay không**. Chỉ viết một task `copy` hoặc `template` rồi chạy thành công chưa đủ để kết luận quy trình triển khai an toàn.

Bài học thuộc chương **Tệp và mẫu** trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. Kiến thức được dùng cùng inventory, kết nối, playbook, biến Jinja2, roles/collections, Ansible Vault, check mode và quy trình rollout nhiều host nhất quán.

Sau bài này, bạn có thể:

1. Dùng `backup: true`, hiểu khi nào có bản cũ, file sao lưu nằm ở đâu và cách đọc `backup_file`.
2. Giải thích thay thế file **nguyên tử (atomic replacement)** và rủi ro của `unsafe_writes`.
3. Dùng `validate` để kiểm tra **file tạm** trước khi thay thế đích; nhận biết giới hạn của việc kiểm tra cú pháp.
4. Phân biệt `--check`, `--diff`, `diff: false`, `no_log: true` và cách giữ secret khỏi output.
5. Quyết định chính sách backup/retention cho file thường và file chứa bí mật.
6. Tự thực hành `copy` trên `localhost` với JSON minh họa, không cần SSH hay tài khoản cloud.

> **Phạm vi:** Các ví dụ chính dành cho POSIX (Linux/macOS) với `ansible.builtin.copy` và `ansible.builtin.template`. Đối với Windows, phải đối chiếu `ansible.windows.win_copy`/`win_template` và đặc điểm filesystem riêng; không mặc định cơ chế giống hệt.

## 2. Những lớp an toàn trong một thay đổi file

```mermaid
flowchart TD
    A["Nguồn trên controller hoặc template Jinja2"] --> B["Chuẩn bị nội dung file mới"]
    B --> C{"Có validate?"}
    C -->|Có| D["Chạy validator trên file tạm"]
    D --> E{"Validator thành công?"}
    E -->|Không| X["Dừng: không thay nội dung đích"]
    E -->|Có| F["Đánh giá nội dung và metadata có đổi?"]
    C -->|Không| F
    F -->|Không| N["Giữ nguyên nội dung hiện tại"]
    F -->|Có| G{"Backup được bật và có bản cũ?"}
    G -->|Có| H["Lưu bản cũ kèm timestamp"]
    G -->|Không| I["Tiếp tục theo chính sách"]
    H --> J["Thay thế file, ưu tiên atomic"]
    I --> J
    J --> K["Báo changed và thông báo handler nếu có"]
    K --> L["Kiểm tra hoạt động của dịch vụ"]
```

Sơ đồ diễn tả quy trình logic; từng module/filesystem có thể thực hiện các bước nội bộ khác nhau. **Backup**, **validation**, **atomic replacement** và **diff** là những cơ chế riêng biệt, không thể dùng cái này thay thế cái kia.

| Cơ chế | Bảo vệ trước nguy cơ | Không bảo đảm |
| --- | --- | --- |
| `backup: true` | Mất khả năng tìm lại bản file cũ sau khi ghi đè | Khôi phục tự động hoặc backup không bị mất cùng ổ đĩa |
| Atomic replacement | Tiến trình đọc một đường dẫn thấy file bị ghi dở | Mọi file được cập nhật như một giao dịch, độ bền tuyệt đối khi mất điện |
| `validate` | Đưa nội dung **không đạt phép kiểm tra** vào đường dẫn đích | Schema, logic và toàn bộ chức năng ứng dụng nếu validator không kiểm tra |
| `--check` | Thử dự đoán thay đổi với task có hỗ trợ | Mọi lỗi runtime hoặc tác dụng của module không hỗ trợ check mode |
| `diff: false` | Nội dung khác biệt của một task xuất hiện trong diff mode | Secrets không thể lộ ở mọi kênh khác |
| `no_log: true` | Đầu ra nhạy cảm trong kết quả/log task thông thường | Mọi chương trình con, debug khác, plugin hoặc log ngoài Ansible |

## 3. Chọn module quản lý file phù hợp

Hai module thường được dùng nhất:

- **`ansible.builtin.copy`**: sao chép file `src` từ controller (mặc định) hoặc ghi nội dung `content`. Thích hợp với file tĩnh; nếu nội dung phụ thuộc biến Jinja2 phức tạp, tài liệu module khuyên dùng `template`.
- **`ansible.builtin.template`**: render file `.j2` trên control node bằng biến từ inventory, play, role và facts; đưa kết quả đến `dest` trên managed node.

Một số module sửa cấu hình theo phần như `lineinfile`, `blockinfile` và `replace` cũng hỗ trợ backup, validation và unsafe write, nhưng phải đọc tài liệu **của từng module** trước khi áp dụng.

Ví dụ cấu hình không nhạy cảm:

```yaml
- name: Triển khai cấu hình ứng dụng
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /etc/myapp/app.conf
    owner: root
    group: root
    mode: '0644'
    backup: true
    unsafe_writes: false
  become: true
```

Ở đây `src` là nguồn phía controller, `dest` là đường dẫn trên managed node; `backup` và `unsafe_writes` là **tham số module**, còn `become` là **task keyword**. Cần tạo thư mục đích và có quyền truy cập trước khi dùng task, chẳng hạn dùng `ansible.builtin.file` trong role phù hợp.

**Mode Unix nên được trích dẫn**, ví dụ `'0644'` hoặc `'0600'`, tránh YAML tự parse thành giá trị số ngoài ý muốn. Quyền file mới phải được khai báo rõ thay vì phụ thuộc umask.

## 4. Kiểm soát sao lưu bằng `backup`

`copy` và `template` hỗ trợ tham số:

```yaml
backup: true
```

Khi đích **đã tồn tại** và cần thay nội dung, Ansible có thể giữ một bản cũ **trên managed node** với tên có timestamp. Tùy module và tình huống, kết quả trả về có trường `backup_file` chứa đường dẫn. Với `copy`/`template`, giá trị mặc định của `backup` là **`false`**.

```yaml
- name: Giữ bản cũ trước khi thay file không chứa secret
  ansible.builtin.copy:
    src: files/myapp.conf
    dest: /etc/myapp/myapp.conf
    mode: '0644'
    backup: true
  become: true
  register: copy_result

- name: Chỉ báo tên backup nếu được tạo
  ansible.builtin.debug:
    msg: "Backup: {{ copy_result.backup_file | default('không có') }}"
```

Tên minh họa:

```text
/etc/myapp/myapp.conf.2026-12-01@10:00:00~
```

Không suy rằng timestamp sẽ luôn có đúng format này; đọc đường dẫn **thực** từ kết quả module hoặc hệ thống lưu trữ.

### 4.1. Các tình huống có/không có backup

| Tình huống | Thay đổi thực tế | Bản cũ để sao lưu? |
| --- | --- | --- |
| File đích chưa tồn tại | Tạo file mới | **Không**; thường không có `backup_file` |
| File đã có và nội dung khác | Thay file | Có thể tạo backup khi `backup: true` |
| File đã đúng nội dung và metadata | Không cần thay | Thông thường không tạo backup mới |
| Chạy với `--check` | Chỉ mô phỏng với module có hỗ trợ | Không tạo bản backup thực trên managed node |
| `backup: false` | Thay file theo chính sách không tự sao lưu | Không tạo bản sao timestamp bằng chính cơ chế này |

Backup **không phải rollback tự động**. Nếu file mới hợp lệ cú pháp nhưng ứng dụng không khởi động sau reload, Ansible không tự chọn bản backup nào để hoàn tác. Bạn cần tiêu chí kiểm tra dịch vụ và quy trình phục hồi riêng.

### 4.2. Backup có thể là một bản plaintext chứa secret cũ

Nếu file nguồn có mật khẩu hoặc token, bản file **trước đó** cũng có thể chứa dữ liệu mật. Bật `backup: true` rồi thay mật khẩu nhiều lần có thể lưu **nhiều phiên bản secret** trên cùng managed node.

Cần cân nhắc:

- Với **file thường**, `backup: true` hữu ích khi có retention, phân quyền và cách tìm backup được chuẩn hóa.
- Với **file mật**, có thể chọn `backup: false` và dựa vào secret manager, backup mã hóa và quy trình rollback có kiểm soát; nếu buộc phải giữ backup trên host thì phải bảo vệ và có kế hoạch dọn dẹp.
- Kiểm tra owner, group, mode, ACL và quyền truy cập **của bản backup thực tế**; đừng giả định sao lưu tự động có chính sách quyền y hệt file mới.
- Không lưu trữ backup trong repo, CI artifact công khai hoặc snapshot thiếu phân quyền; giới hạn quyền đọc của tài khoản vận hành.
- Snapshot cùng ổ đĩa có thể mất cùng lúc khi host hỏng. Hạ tầng quan trọng vẫn cần phương án backup độc lập.

**Phân biệt:** Git theo dõi phiên bản **file nguồn/template**, không chứa toàn bộ dữ liệu runtime cũ trên host. Backup timestamp giúp khôi phục bản đang sử dụng trước thay đổi, không thay thế Git review hoặc hệ thống backup tập trung.

## 5. Thay thế nguyên tử giảm rủi ro đọc file đang ghi dở

Ghi một file cấu hình trực tiếp vào đường dẫn cuối có thể khiến ứng dụng đọc file ở trạng thái chưa hoàn chỉnh: đầu file đã thay nhưng phần cuối chưa kịp ghi. Trên filesystem phù hợp, Ansible sử dụng quy trình tạo/chuẩn bị nội dung mới rồi **thay thế đường dẫn đích bằng thao tác nguyên tử** để hạn chế trạng thái trung gian này.

Ví dụ:

```yaml
- name: Thay cấu hình bằng cơ chế an toàn mặc định
  ansible.builtin.template:
    src: templates/service.conf.j2
    dest: /etc/myapp/service.conf
    owner: root
    group: root
    mode: '0644'
    unsafe_writes: false
  become: true
```

`unsafe_writes: false` là giá trị mặc định của `copy` và `template`. Trên filesystem hỗ trợ nguyên tử, tiến trình mở file tại đích thường thấy **bản cũ hoặc bản mới**, thay vì bản đang được ghi dở.

### 5.1. Atomic không đồng nghĩa giao dịch hoàn chỉnh

Thay thế một file một cách nguyên tử **không** có nghĩa:

1. Nhiều file trong cùng role đều đổi đồng thời. Trong một khoảng ngắn, ứng dụng có thể đọc một file mới và một file cũ.
2. Tiến trình đang giữ file descriptor của inode cũ tự chuyển sang nội dung mới; nó có thể cần reload hoặc mở lại file.
3. File được đồng bộ bền vững trước mọi sự cố điện/đĩa; durability phụ thuộc filesystem và hệ thống.
4. Cấu hình hợp lệ logic hay dịch vụ hoạt động; cần validation, restart/reload và health check.
5. Hai job cấu hình cùng file được phối hợp; vẫn cần điều phối tránh các lượt triển khai chồng lên nhau.
6. Bản backup không còn cần thiết; atomic không bảo đảm rollback.

## 6. `unsafe_writes`: chỉ cho phép fallback, không cưỡng bức ghi trực tiếp

Một số bind mount của Docker, container volume hoặc filesystem đặc biệt không cho phép thao tác thay thế nguyên tử mà Ansible thực hiện. Khi gặp sự cố này, module có tham số:

```yaml
unsafe_writes: true
```

Theo tài liệu chính thức, tham số **cho phép Ansible fallback sang phương pháp ghi không an toàn khi thao tác atomic thất bại**; nó **không ép Ansible luôn dùng phương pháp không an toàn**.

| Giá trị | Ý nghĩa | Đánh đổi |
| --- | --- | --- |
| `unsafe_writes: false` | Giữ cơ chế an toàn mặc định; có thể báo lỗi nếu không thể thay nguyên tử | Hạn chế race, nhưng một số mount không hỗ trợ |
| `unsafe_writes: true` | Cho phép phương thức không an toàn khi atomic không chạy được | Có thể gây **race condition**, nội dung đọc dở hoặc dữ liệu hỏng |

**Không bật `unsafe_writes: true` như phản xạ khi task lỗi.** Hãy kiểm tra đường dẫn/mount, permission, container boundary, filesystem và khả năng quản lý cả thư mục thay vì một bind-mounted file. Nếu vẫn phải dùng fallback, chỉ áp dụng cho task xác định, kiểm thử trên hệ thống tương đương production và có phương án phục hồi.

### Ví dụ quyết định theo tình huống

Một service đọc `/etc/myapp/config.yml` từ bind-mounted file. Cập nhật bằng rename có thể thất bại vì đường dẫn file đang là mount point. Cờ `unsafe_writes: true` đôi khi cho phép thay nội dung, nhưng service có thể thấy file đang ghi. Phương án tốt hơn có thể là quản lý dữ liệu ở thư mục có hỗ trợ atomic rồi thay pointer/config qua cơ chế của orchestrator, nếu kiến trúc cho phép.

## 7. `validate`: kiểm tra file tạm trước khi ghi đè

`copy`/`template` hỗ trợ tham số `validate`: lệnh được thực thi **trên managed node**, nhận đường dẫn **file tạm** được chuẩn bị. Nếu validator trả lỗi, Ansible không đưa nội dung mới không hợp lệ vào đích.

```yaml
- name: Kiểm tra JSON trước khi thay thế
  ansible.builtin.template:
    src: templates/app.json.j2
    dest: /etc/myapp/app.json
    owner: root
    group: root
    mode: '0640'
    backup: true
    unsafe_writes: false
    validate: '/usr/bin/python3 -m json.tool %s'
  become: true
```

Ở đây `%s` là placeholder bắt buộc cho **đường dẫn file tạm**; Ansible thay thế trước khi gọi validator. Máy đích phải có `/usr/bin/python3` và module chuẩn `json.tool`. Nếu interpreter đặt ở đường dẫn khác, hãy thay lệnh phù hợp môi trường thật.

**Giới hạn cần nhớ:**

- `validate` chạy lệnh với cách truyền đối số an toàn, **không qua shell**; shell pipe, redirection hoặc wildcard expansion không hoạt động như lệnh bash bình thường.
- `python3 -m json.tool` chỉ kiểm tra **cú pháp JSON**, không hiểu trường nào bắt buộc, version ứng dụng nào hỗ trợ hoặc service đang khỏe.
- Một validator có tác dụng thay đổi trạng thái hoặc ghi secrets ra log là lựa chọn không phù hợp; dùng trình kiểm tra **read-only** có mã thoát rõ.
- File hợp lệ cú pháp vẫn có thể gây lỗi runtime sau khi được cài vào đích. Cần test phù hợp ứng dụng và health check sau reload.
- `validate` không sửa được filesystem không hỗ trợ atomic replacement và không thay thế chính sách backup.

Ví dụ chính thức khác là dùng `visudo` với `%s` để xác thực cú pháp trước khi thay sudoers. Không thử trực tiếp lên file hệ thống nhạy cảm trên máy production nếu chưa có khả năng phục hồi truy cập.

## 8. Phân biệt `--check`, `--diff` và `diff: false`

Có ba lựa chọn thường được dùng khi review playbook:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --check
ansible-playbook -i inventory.ini site.yml --check --diff
```

| Cơ chế | Mục đích | Có ghi thay đổi thật không? |
| --- | --- | --- |
| `--syntax-check` | Phân tích YAML và cấu trúc playbook | Không thực thi task |
| `--list-hosts` | Xem host pattern và phạm vi đích | Không thực thi task |
| `--check` | Mô phỏng tác động với module **hỗ trợ check mode** | Thông thường không đối với task được mô phỏng; không bảo đảm mọi module hỗ trợ |
| `--diff` | Hiển thị nội dung/metadata khác biệt của module hỗ trợ diff | **Có thể có**: nếu không kèm `--check`, playbook vẫn chạy thật |
| `--check --diff` | Mô phỏng và in khác biệt dự kiến | Không ghi đè đối với những task thật sự hỗ trợ check mode |
| `diff: false` | Tắt diff cho **task cụ thể** | Không quyết định task có chạy thật hay không |

**Lỗi nguy hiểm:** `ansible-playbook site.yml --diff` **không phải dry run**. Người chạy có thể nghĩ chỉ đang xem trước, nhưng lệnh này có thể triển khai file thật. Muốn mô phỏng, phải dùng `--check` khi module có hỗ trợ.

Ansible docs xác nhận `copy` và `template` hỗ trợ check mode và diff mode. Tuy nhiên playbook có thể chứa các task khác như `command` hoặc công cụ tùy biến không hỗ trợ mô phỏng đầy đủ. Một lượt `--check` thành công **không thay thế** staging, validation và health check sau rollout.

### 8.1. Diff có thể lộ cả giá trị cũ lẫn giá trị mới

Giả sử file cấu hình chứa khóa kết nối database. Một diff minh họa:

```diff
--- before
+++ after
-db_password=example_old_password
+db_password=example_new_password
```

Cả hai chuỗi đều chỉ là **dữ liệu giả**. Nhưng nếu đó là credential thật, phần diff có thể nằm trong:

- Terminal được chia sẻ màn hình hoặc lịch sử ghi log.
- CI/CD job logs, AWX/automation controller events, log aggregator.
- Artifact lưu dài hạn, thông báo lỗi hoặc bản chụp màn hình điều tra sự cố.
- Hệ thống giám sát có quyền xem output nhưng không có quyền đọc file trên managed node.

Ansible Vault bảo vệ **secret khi lưu trong repo/source**. Tại thời điểm template được render và ghi lên máy đích, nội dung đã ở dạng plaintext; một công cụ diff không hiểu chính sách bảo mật vẫn có thể in ra.

### 8.2. Tắt diff cho riêng task nhạy cảm

Cách dùng đúng là đặt `diff: false` **ngang cấp tên module**, không đặt bên trong `ansible.builtin.template:`:

```yaml
- name: Triển khai cấu hình bí mật không xuất diff
  ansible.builtin.template:
    src: templates/secret.json.j2
    dest: /etc/myapp/secret.json
    owner: root
    group: root
    mode: '0600'
    backup: false
    unsafe_writes: false
    validate: '/usr/bin/python3 -m json.tool %s'
  become: true
  diff: false
  no_log: true
```

Trong task này:

- `diff: false` là **task keyword**, vô hiệu hóa diff cho task ngay cả khi playbook được gọi với `--diff`.
- `no_log: true` là **task keyword** kiểm soát việc đưa dữ liệu của task vào output/log thông thường.
- `backup: false` là **tham số module**: không lưu thêm bản backup plaintext timestamp bằng cơ chế module.
- `mode: '0600'` hạn chế quyền file trên hệ Unix; cần xác minh owner, ACL và quyền directory.
- `validate` chặn cú pháp JSON không hợp lệ, nhưng bản thân validator cũng phải tránh in dữ liệu nhạy cảm.

**`no_log: true` không bảo đảm mọi kênh đều bị che.** Theo tài liệu logging, debugging, chương trình con và một số nguồn log khác vẫn cần chính sách riêng. Không `debug` biến có password ở task khác, không đưa token vào task name, không in registered results chứa secrets và không xuất artifacts nguy hiểm.

### 8.3. `diff: false` khác `backup: false`

| Câu lệnh/keyword | Đối tượng kiểm soát | Điều nó **không** bảo vệ |
| --- | --- | --- |
| `diff: false` | Nội dung so sánh trong output diff của task | Bản sao trên đĩa và output nhạy cảm từ nguồn khác |
| `no_log: true` | Thông tin task được Ansible hiển thị/lưu log thông thường | Log do tiến trình ngoài Ansible, bản plaintext ở đích |
| `backup: false` | Backup timestamp do module tạo | Diff hoặc snapshot tự động của hệ thống khác |
| `mode: '0600'` | Quyền truy cập theo mode Unix cho file đích | Lộ qua log, người có đặc quyền hoặc backup lưu nơi khác |
| Ansible Vault | Dữ liệu mã hóa trong file/source theo cách dùng Vault | Diff plaintext sau render hoặc log tác vụ |

Có thể cần **tất cả** các lớp này, cùng với phân quyền CI, policy retention, secret manager, masking và quyền đọc file hệ thống.

## 9. Quyết định backup và diff theo phân loại dữ liệu

| Loại file | Backup bằng Ansible | Diff trong output | Chính sách bổ sung |
| --- | --- | --- | --- |
| Cấu hình thông thường, không chứa secret | `backup: true` nếu cần khôi phục nhanh | Có thể cho phép trên môi trường được kiểm soát | Quản lý owner/mode, validation và retention |
| Cấu hình chứa token/password/key | Cân nhắc `backup: false` hoặc backup mã hóa theo chính sách riêng | `diff: false`, thường `no_log: true` | Vault/secret manager, quyền `0600`, không debug dữ liệu |
| Cấu hình nội bộ không có credential nhưng có IP/host nhạy cảm | Tùy mức độ ảnh hưởng | Có thể cần `diff: false` | Kiểm soát người xem job logs |
| Tệp cấu hình yêu cầu rollback bắt buộc | Có backup **được kiểm chứng** và hướng dẫn restore | Tùy nội dung | Thử phục hồi, health check và bản ghi thay đổi |
| File công khai, dễ tái tạo | Có thể không cần backup mỗi lần | Có thể xem diff | Vẫn cần validation và quyền phù hợp |

Đây là các gợi ý kỹ thuật, không phải quy định bắt buộc cho mọi hệ thống. Khi tổ chức có chính sách lưu trữ/khôi phục riêng, cần tuân theo chính sách và xác minh cả các **backup do nền tảng khác tạo**.

## 10. Lab thực hành trên `localhost`

Lab không cần SSH hay server thật, chỉ tạo một file JSON **không chứa bí mật** tại `/tmp/ansible-file-safety-lab.json` trên control node POSIX. Mục đích: quan sát khi nào file thay đổi, khi nào tạo backup, validator hoạt động ra sao và nội dung nào được in khi bật diff.

### 10.1. Tạo playbook

Lưu file `file-safety-lab.yml`:

```yaml
---
- name: Thực hành copy với backup và kiểm tra JSON
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Đảm bảo file JSON lab hợp lệ
      ansible.builtin.copy:
        dest: /tmp/ansible-file-safety-lab.json
        content: |
          {
            "app": "demo",
            "version": 1,
            "enabled": true
          }
        mode: '0600'
        backup: true
        unsafe_writes: false
        validate: '/usr/bin/python3 -m json.tool %s'
      register: file_update

    - name: Xem trạng thái và đường dẫn backup nếu có
      ansible.builtin.debug:
        msg:
          - "changed={{ file_update.changed }}"
          - "backup={{ file_update.backup_file | default('chưa có') }}"
```

**Điều kiện:** máy lab có Ansible và `/usr/bin/python3` với module chuẩn `json.tool`. Nếu `python3` nằm ở đường dẫn khác, chỉnh `validate` theo đường dẫn thực trước khi chạy. Không dùng địa chỉ `/tmp` cho secrets thực.

### 10.2. Kiểm tra và chạy lần đầu

```bash
ansible --version
ansible-playbook -i 'localhost,' file-safety-lab.yml --syntax-check
ansible-playbook -i 'localhost,' file-safety-lab.yml --list-hosts
ansible-playbook -i 'localhost,' file-safety-lab.yml --check --diff
ansible-playbook -i 'localhost,' file-safety-lab.yml
```

Với file chưa tồn tại, lượt chạy thật tạo JSON version `1` và báo `changed: true`. `backup: true` **không thể tạo bản cũ** nếu chưa có file, nên `backup_file` thường không có.

Lưu ý: các công cụ đang chạy Ansible bằng interpreter nào không quyết định lệnh validation `/usr/bin/python3` có tồn tại. Validator **tự dùng đường dẫn cụ thể** được cấu hình trên máy thực thi.

### 10.3. Chạy lần thứ hai khi nội dung đã đúng

```bash
ansible-playbook -i 'localhost,' file-safety-lab.yml
```

Khi nội dung và metadata không đổi, task `copy` thông thường báo `changed: false`. Đây là tính idempotent của module. Không có lý do lưu thêm một backup timestamp chỉ vì bạn chạy playbook lần nữa.

### 10.4. Thay đổi hợp lệ và quan sát backup

Trong `content`, thay duy nhất:

```json
"version": 1
```

thành:

```json
"version": 2
```

Kiểm tra và triển khai:

```bash
ansible-playbook -i 'localhost,' file-safety-lab.yml --check --diff
ansible-playbook -i 'localhost,' file-safety-lab.yml
```

Kỳ vọng: Ansible dự đoán có thay đổi, sau đó ghi bản mới và có thể tạo một backup timestamp của bản version `1`. Lúc này `file_update.backup_file` có thể chứa đường dẫn. Nếu bản sao không xuất hiện, xem kết quả module, trạng thái file, quyền filesystem và môi trường thực thay vì đoán tên.

**Chỉ dùng `--diff` trong lab này vì JSON là dữ liệu giả và không chứa secret**. Khi thay bằng file production có dữ liệu nhạy cảm, tắt diff ở cấp task.

### 10.5. Cố ý làm JSON sai và kiểm tra validation

Sửa `content` thành:

```json
{
  "app": "demo"
  "version": 3
}
```

Lệnh `python3 -m json.tool` sẽ không chấp nhận JSON thiếu dấu phẩy. Chạy playbook trên file lab:

```bash
ansible-playbook -i 'localhost,' file-safety-lab.yml
```

Task sẽ báo lỗi validation; nội dung JSON lỗi **không được cài lên `dest`**. Kiểm tra nội dung file đích vẫn là bản hợp lệ version `2` (nếu bạn đã hoàn thành bước 10.4). Sau đó sửa JSON lại cho đúng.

**Không thử cách tạo file lỗi này trên cấu hình hệ thống thật.** Việc có `validate` là để tránh triển khai file sai, không phải để thử phá file production.

## 11. Sử dụng `template` với biến Jinja2

`copy.content` dạng literal phù hợp lab. Cấu hình thật thường thay theo host/environment nên cần `template`.

Ví dụ nội dung nguồn **`templates/service.json.j2`**:

```jinja2
{
  "name": {{ app_name | to_json }},
  "port": {{ app_port | int }},
  "enabled": {{ app_enabled | bool | to_json }}
}
```

`to_json` escape chuỗi theo chuẩn JSON thay vì tự ghép dấu nháy. Các biến phải được **kiểm tra kiểu và miền giá trị** từ trước; `int` hoặc `bool` không thay thế kiểm tra input hợp lệ.

Một task triển khai cấu hình **không mật**:

```yaml
- name: Ghi cấu hình JSON hợp lệ
  ansible.builtin.template:
    src: templates/service.json.j2
    dest: /etc/myapp/service.json
    owner: root
    group: root
    mode: '0644'
    backup: true
    unsafe_writes: false
    validate: '/usr/bin/python3 -m json.tool %s'
  become: true
  notify: Reload myapp
```

Nếu nội dung có secrets, thiết kế lại: lưu nguồn bí mật qua Vault/secret manager, dùng mode phù hợp, `backup: false` khi chưa có cơ chế sao lưu secrets được bảo vệ, đồng thời đặt `diff: false` và `no_log: true` **ngang cấp module**.

### 11.1. Handler, kiểm tra dịch vụ và rollout từng lô

Một task ghi file báo `changed: true` có thể thông báo handler; việc sửa file không tự động khiến ứng dụng đọc lại cấu hình.

```yaml
---
- name: Triển khai cấu hình theo lô
  hosts: app_servers
  become: true
  serial: 2

  tasks:
    - name: Ghi JSON nếu có thay đổi
      ansible.builtin.template:
        src: templates/service.json.j2
        dest: /etc/myapp/service.json
        owner: root
        group: root
        mode: '0644'
        backup: true
        validate: '/usr/bin/python3 -m json.tool %s'
        unsafe_writes: false
      notify: Reload myapp

  handlers:
    - name: Reload myapp
      ansible.builtin.service:
        name: myapp
        state: reloaded
```

`handlers:` ở **cấp play**, không phải bên trong task. Ví dụ đòi hỏi inventory có `app_servers`, service `myapp` tồn tại, thư mục đích đã được tạo và ứng dụng có hỗ trợ reload.

`serial: 2` giới hạn số host của mỗi batch; nó **không tạo một giao dịch atomic giữa hai host**. Thực tế cần health check sau reload và cơ chế dừng nếu dịch vụ không hoạt động. Không giả định file được validate đồng nghĩa service sẽ chạy ổn.

Trước một đợt thay đổi:

```bash
ansible-playbook -i inventory.ini rollout.yml --syntax-check
ansible-playbook -i inventory.ini rollout.yml --list-hosts
ansible-playbook -i inventory.ini rollout.yml --check --limit app01
```

Chỉ thêm `--diff` sau khi đã kiểm tra mọi task có thể hiển thị nội dung nhạy cảm. Với cấu hình nhiều file phụ thuộc nhau, cần thiết kế staging/validation và thứ tự reload phù hợp.

## 12. Khôi phục file khi deployment lỗi

Một backup được tạo thành công không có nghĩa Ansible tự chọn nó và rollback khi ứng dụng gặp lỗi. Quy trình khôi phục tối thiểu:

1. **Dừng rollout** trước khi ảnh hưởng thêm host. Xác định alias, địa chỉ đích và phạm vi đã thay đổi.
2. Xem `backup_file` và nguồn log an toàn để chọn **đúng backup của đúng máy, đúng đợt triển khai**.
3. Kiểm tra file cũ bằng validator thích hợp; xác minh owner, group, mode, ACL và trạng thái secret.
4. Khôi phục bằng tác vụ đã duyệt hoặc backup platform, **không tự đoán** backup timestamp.
5. Reload/restart dịch vụ theo tài liệu, kiểm tra health/metric, rồi quyết định có tiếp tục các batch khác hay không.
6. Ghi kết quả và giải quyết nguyên nhân gốc khiến cấu hình mới thất bại.

Ví dụ tác vụ restore **chỉ để minh họa**, dùng sau khi thay đường dẫn `BACKUP_DA_XAC_MINH` bằng đường dẫn thật:

```yaml
- name: Khôi phục JSON từ backup trên managed node
  ansible.builtin.copy:
    src: /etc/myapp/service.json.BACKUP_DA_XAC_MINH
    dest: /etc/myapp/service.json
    remote_src: true
    mode: preserve
    validate: '/usr/bin/python3 -m json.tool %s'
  become: true
```

`remote_src: true` yêu cầu `copy` đọc `src` **trên managed node**, thay vì controller. `mode: preserve` là lựa chọn phù hợp khi copy từ nguồn remote theo ràng buộc của module; **phải xác minh mode/owner của đích sau restore**, bởi quyền của backup chưa chắc là quyền production mong muốn.

Khi file chứa bí mật đã bị lộ hoặc đã rotation, việc phục hồi secret cũ có thể **không được phép**. Cần tuân theo playbook xử lý sự cố và quy trình phát hành secret mới, không hoàn tác một cách tùy tiện.

## 13. Checklist trước khi triển khai

- [ ] Inventory, `hosts` và `--limit` đã được xác minh bằng `--list-hosts`; không có managed node ngoài phạm vi.
- [ ] Nguồn `copy.src`/`template.src` được review, biến Jinja2, Vault và role/collection version được kiểm soát.
- [ ] File có `owner`, `group`, `mode` rõ ràng; với file mật, quyền tối thiểu và ACL phù hợp.
- [ ] Đã xác định có cần `backup: true` không, có quy định retention và quyền truy cập file backup.
- [ ] `unsafe_writes` giữ `false` trừ khi có ngoại lệ được đánh giá rủi ro và phê duyệt.
- [ ] `validate` dùng lệnh read-only có `%s`, có exit code đáng tin và kiểm tra đúng định dạng.
- [ ] `diff: false`/`no_log: true` được đặt đúng cấp **task** cho cấu hình nhạy cảm.
- [ ] Không in secret trong tên task, debug, callback, logs hoặc CI artifacts; file backup cũng được kiểm soát.
- [ ] Đã chạy `--syntax-check`, `--list-hosts` và `--check`; chỉ bật `--diff` khi quyền xem output phù hợp.
- [ ] Có handler, kiểm tra dịch vụ sau thay đổi, triển khai theo lô và phương án rollback đủ điều kiện thực hiện.

## 14. Bài tập có đáp án

### Bài 1. Khi nào có `backup_file`?

**Tình huống:** playbook dùng `backup: true`, lần đầu tạo file không có `backup_file`, lần hai chạy không đổi nội dung cũng không có.

**Đáp án:** bình thường. Lần đầu **không có file cũ**, lần hai **không có thay đổi cần thay thế**. `backup_file` chỉ được trả về khi module thực sự tạo backup theo điều kiện hỗ trợ; dùng `default(...)` hoặc `is defined` khi truy cập.

### Bài 2. `--diff` có phải chế độ xem trước?

**Đáp án:** không. Chạy playbook với chỉ `--diff` vẫn có thể **thay file thật**. Với module hỗ trợ mô phỏng, `--check --diff` mới vừa dự đoán vừa in khác biệt. Không dùng diff cho file có secrets nếu chưa che đầu ra.

### Bài 3. Đã dùng Vault thì có bật diff cho file chứa password được không?

**Đáp án:** Vault bảo vệ dữ liệu **lúc lưu**, không tự che giá trị sau render. Nên dùng `diff: false` và `no_log: true` trên task; hạn chế output, backup plaintext, artifact và quyền truy cập file.

### Bài 4. `unsafe_writes: true` có nghĩa là luôn ghi không an toàn?

**Đáp án:** không. Nó **cho phép fallback** khi thao tác atomic thất bại. Rủi ro gồm race condition và ứng dụng đọc cấu hình chưa ghi xong. Chỉ dùng khi không thể thay đổi kiến trúc/mount và có phê duyệt.

### Bài 5. JSON đúng cú pháp nhưng dịch vụ không hoạt động

**Đáp án:** `validate` dựa trên `json.tool` chỉ kiểm tra cú pháp JSON, không hiểu schema hoặc dependency của ứng dụng. Cần kiểm tra nội dung hợp đồng, test config thực và health check sau reload.

### Bài 6. Chọn cấp của các khóa

```yaml
- name: Ghi secret
  ansible.builtin.template:
    src: templates/secret.j2
    dest: /etc/myapp/secret.conf
    backup: false
    unsafe_writes: false
  diff: false
  no_log: true
```

**Đáp án:** `src`, `dest`, `backup` và `unsafe_writes` thuộc mapping tham số **module `template`**; `diff`, `no_log` là **task keywords** nằm ngang cấp tên module. `name` là mô tả task.

### Bài 7. Tại sao cần hạn chế `backup: true` với secret?

**Đáp án:** mỗi lần rotation có thể để lại **secret cũ** trong file timestamp trên managed node. Nếu người đọc backup có quyền rộng hơn người đọc file hiện hành, chính sách bảo mật bị phá vỡ. Cần backup mã hóa, retention, quyền truy cập và quy trình thu hồi/rotation.

### Tự kiểm tra

- [ ] Tôi biết backup nằm ở managed node, không mặc định là bản Git hay file download về controller.
- [ ] Tôi hiểu atomic replacement không bảo đảm nhiều file hoặc nhiều host thay cùng lúc.
- [ ] Tôi biết `unsafe_writes: true` chỉ cho phép fallback và có rủi ro.
- [ ] Tôi dùng được `validate` với `%s` và phân biệt validation với health check.
- [ ] Tôi hiểu `--diff` một mình vẫn có thể thực hiện thay đổi thật.
- [ ] Tôi tắt diff cho secret và quản lý backup/retention theo phân loại dữ liệu.
- [ ] Tôi có phương án rollout, giám sát và khôi phục sau một cấu hình lỗi.

## 15. Tài liệu tham khảo chính thức

1. [`ansible.builtin.copy` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html): `backup`, `mode`, `unsafe_writes`, `validate`, `remote_src`, `backup_file`, check/diff mode.
2. [`ansible.builtin.template` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): render template, backup, atomic fallback, validation và diff.
3. [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): `--check`, `--diff` và `diff: false`.
4. [Ansible — Logging Ansible output](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html): `no_log`, quản lý output và giới hạn của việc che secret.
5. [Ansible — Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): phân biệt task keywords `diff`, `no_log`, `notify` và tham số module.
6. [`ansible.builtin.lineinfile` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/lineinfile_module.html): backup, validation và phương pháp chỉnh một dòng.
7. [`ansible.builtin.blockinfile` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/blockinfile_module.html): quản lý khối cấu hình có marker và backup.
8. [Ansible — Encrypting content with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_encrypting_content.html): bảo vệ dữ liệu mật tại nguồn.
9. [Ansible — Handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): thông báo reload/restart chỉ khi task đổi trạng thái.
10. [Ansible — Strategies and rolling updates](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): `serial`, rollout nhiều host.

**Ghi nhớ:** `backup` giúp giữ bản trước khi thay nếu có chính sách lưu giữ phù hợp; atomic replacement giảm nguy cơ file đang ghi dở; `validate` bảo đảm điều kiện nội dung do bạn định nghĩa; `diff: false` và `no_log: true` giúp hạn chế lộ dữ liệu qua output. Với cấu hình production, bốn lớp kiểm soát này phải kết hợp với phân quyền, Vault/secret management, health check và rollback có kiểm soát.


