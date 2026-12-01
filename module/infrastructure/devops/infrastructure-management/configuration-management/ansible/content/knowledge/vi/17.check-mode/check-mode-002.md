# Đọc `--diff` để đánh giá thay đổi trước và sau trong Ansible

Khi Ansible quản lý cấu hình trên nhiều máy, trạng thái `changed` cho biết task có thay đổi nhưng không nói rõ nội dung nào bị thay thế. Diff mode giúp review before/after với những module hỗ trợ, đặc biệt là các module quản lý tệp.

**Phân biệt quan trọng:** `--diff` chạy độc lập không phải dry run; playbook vẫn có thể áp dụng thay đổi. Muốn xem dự kiến mà không áp dụng, kết hợp `--check --diff`.

## Mục tiêu học tập

Sau bài này, bạn có thể phân biệt `--diff`, `--check`, đọc unified diff, nhận diện giới hạn module, bảo vệ secrets và xây dựng quy trình review trước triển khai.

## 1. Ba cách chạy cần phân biệt

| Lệnh | Ý nghĩa | Có áp dụng thay đổi? |
| --- | --- | --- |
| `ansible-playbook site.yml` | Chạy bình thường. | Có. |
| `ansible-playbook site.yml --diff` | Chạy bình thường và yêu cầu hiển thị diff. | **Có**. |
| `ansible-playbook site.yml --check` | Yêu cầu module dự đoán trạng thái. | Module hỗ trợ không áp dụng thay đổi. |
| `ansible-playbook site.yml --check --diff` | Check mode kết hợp diff mode. | Không áp dụng thay đổi bởi module hỗ trợ check mode; hiển thị diff dự kiến nếu module cũng hỗ trợ diff. |

```bash
ansible-playbook -i inventory/hosts.ini site.yml --check --diff
```

Đây là lệnh review trước triển khai. Module không hỗ trợ check mode có thể bị bỏ qua; module chỉ hỗ trợ check mode mà không hỗ trợ diff có thể không có before/after.

## 2. Cách đọc unified diff

```diff
--- before: /etc/example/app.conf
+++ after: /etc/example/app.conf
` -1,7 +1,7 `
 [server]
-listen_port = 8080
+listen_port = 8443
 host = 0.0.0.0

 [logging]
-level = debug
+level = info
 format = json
```

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `--- before` | Nội dung hiện tại/bản cũ. |
| `+++ after` | Nội dung dự kiến/bản mới. |
| `` -1,7 +1,7 `` | Vùng dòng được so sánh. |
| Dòng bắt đầu `-` | Nội dung bị loại bỏ hoặc thay thế. |
| Dòng bắt đầu `+` | Nội dung được thêm vào. |
| Dòng không có dấu cộng/trừ | Dòng ngữ cảnh. |

Trong ví dụ, cổng đổi từ 8080 sang 8443 và log level từ debug sang info. Người review cần đánh giá ảnh hưởng tới firewall, reverse proxy, health check và client.

## 3. Module nào tạo diff?

Diff mode thường hữu ích nhất với module quản lý tệp.

| Module | Check mode | Diff mode | Ghi chú |
| --- | --- | --- | --- |
| `ansible.builtin.template` | Hỗ trợ | Hỗ trợ | Review nội dung render từ Jinja2. |
| `ansible.builtin.copy` | Hỗ trợ | Hỗ trợ | So sánh nội dung tệp. |
| `ansible.builtin.lineinfile` | Hỗ trợ | Hỗ trợ | Dòng được thêm, sửa hoặc xóa. |
| `ansible.builtin.blockinfile` | Hỗ trợ | Hỗ trợ | Vùng nội dung giữa markers. |
| `ansible.builtin.replace` | Hỗ trợ | Hỗ trợ | Phần nội dung bị thay thế. |
| `ansible.builtin.file` | Hỗ trợ | Một phần | Có thể hiển thị owner/mode; không có diff nội dung cho mọi trạng thái. |
| `ansible.builtin.command` | Một phần | Không có diff hữu ích | Không biết trạng thái mong muốn của lệnh tùy ý. |
| `ansible.builtin.shell` | Một phần | Không có diff hữu ích | Không thể suy ra before/after chung cho mọi lệnh shell. |
| `ansible.builtin.service` | Tùy module/task | Không có diff nội dung | Trạng thái dịch vụ không phải nội dung tệp. |

Các thuộc tính check/diff độc lập. Một module có thể hỗ trợ dự đoán thay đổi mà không thể tạo diff; module khác có thể in diff khi chạy thật nhưng không mô phỏng hoàn chỉnh. Luôn xem thuộc tính của module và đúng phiên bản đang dùng.

## 4. Ví dụ review template

Giả sử tệp `templates/app.conf.j2`:

```jinja2
[server]
listen_port = {{ app_port }}
workers = {{ app_workers }}

[logging]
level = {{ log_level }}
```

Playbook:

```yaml
---
- name: Review cau hinh ung dung
  hosts: app
  become: true
  gather_facts: false
  vars:
    app_port: 8443
    app_workers: 4
    log_level: info
  tasks:
    - name: Render cau hinh
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/example/app.conf
        owner: root
        group: root
        mode: "0640"
      notify: example : Reload application

  handlers:
    - name: example : Reload application
      ansible.builtin.service:
        name: example
        state: reloaded
```

Chạy trên một host đại diện:

```bash
ansible-playbook -i inventory/hosts.ini review-app.yml --check --diff --limit app01
```

Nếu template khác file hiện tại, Ansible có thể hiển thị diff dự kiến. Nếu giống nhau, task thường báo `ok`. Handler reload không thực hiện một reload thật trong check mode; không coi điều đó là bằng chứng dịch vụ đã áp dụng cấu hình.

## 5. Giới hạn của check mode

Check mode không phải bản sao hoàn hảo của chạy thật. Ví dụ task trước dự kiến tạo một thư mục nhưng chưa tạo thật; task sau lại cần thư mục đó để đọc file. Task sau có thể không hoàn thành hoặc không tạo được diff như khi chạy bình thường.

Các tình huống thường gặp:

- Task phụ thuộc file/thư mục được tạo ở task trước.
- Task register kết quả từ lệnh bị skip trong check mode.
- Module không hỗ trợ check mode.
- Điều kiện `when` phụ thuộc dữ liệu chỉ có sau khi thực thi thật.
- Module chỉ dự đoán một phần hành vi.

Do đó hãy đọc cả trạng thái task `skipped`, dữ liệu register và thông báo của module, không chỉ nhìn recap `changed`.

Diff cũng không thay thế kiểm thử ứng dụng. Nội dung tệp có thể đúng hình thức nhưng sai schema hoặc khiến dịch vụ không khởi động. Hãy validate cấu hình theo công cụ của ứng dụng trước khi reload/restart.

## 6. Bảo vệ dữ liệu nhạy cảm

Diff có thể hiển thị cả nội dung cũ và mới. Nếu tệp chứa mật khẩu, token, API key, private key hoặc dữ liệu cá nhân, output diff có thể làm lộ bí mật. Dòng bị xóa vẫn có thể xuất hiện với dấu `-`.

Dùng `diff: false` cho task nhạy cảm:

```yaml
- name: Ghi cau hinh co API token
  ansible.builtin.template:
    src: templates/agent.conf.j2
    dest: /etc/example/agent.conf
    owner: root
    group: root
    mode: "0600"
  diff: false
```

Phân biệt:

| Cơ chế | Tác dụng |
| --- | --- |
| `diff: false` | Tắt before/after diff của task. |
| `no_log: true` | Ẩn kết quả task rộng hơn khỏi output/callback. |
| Ansible Vault | Mã hóa secrets khi lưu trữ. Không tự che mọi output runtime. |

Nếu token nằm trong module arguments hoặc kết quả API, `diff: false` chưa đủ; cân nhắc `no_log: true`, lưu secret bằng Vault/secret manager và không in biến bí mật qua debug. `no_log` cũng không làm mọi lệnh debug an toàn.

Có thể bật `diff: true` cho task có nội dung đã xác nhận không nhạy cảm. Từ khóa này không tạo được diff cho module không hỗ trợ diff mode. Tránh bật `DIFF_ALWAYS` trên controller dùng chung nếu repository có tệp chứa secrets.

## 7. Giới hạn phạm vi review

Diff trên nhiều host có thể tạo output lớn. Giới hạn một host hoặc một nhóm nhỏ:

```bash
ansible-playbook -i inventory/hosts.ini site.yml --check --diff --limit app01
```

Một quy trình mở rộng dần:

1. Review một host đại diện của từng nhóm cấu hình.
2. Kiểm tra host có biến riêng hoặc trạng thái lệch chuẩn.
3. Mở rộng sang batch staging.
4. Triển khai production theo serial đã phê duyệt.

Không giả định một host đại diện cho cả nhóm nếu `host_vars`, facts, phiên bản hệ điều hành hoặc trạng thái file khác nhau.

Kết hợp các bước:

```bash
ansible-playbook -i inventory/hosts.ini site.yml --syntax-check
ansible-playbook -i inventory/hosts.ini site.yml --list-hosts
ansible-playbook -i inventory/hosts.ini site.yml --check --diff --limit app01
```

- `--syntax-check`: kiểm tra cú pháp playbook.
- `--list-hosts`: xác định host được chọn.
- `--check --diff`: dự đoán và hiển thị các thay đổi của module hỗ trợ.

## 8. Quy trình review trước triển khai

```text
Kiểm tra cú pháp
      |
      v
Xác định inventory và host
      |
      v
Check mode + diff trên phạm vi hẹp
      |
      v
Review before / after và secrets
      |
      v
Validate theo ứng dụng
      |
      v
Phê duyệt
      |
      v
Triển khai thật theo batch
      |
      v
Health check và xác minh trạng thái
```

Người review cần xác nhận:

- Tệp nào được thêm, sửa hoặc xóa.
- Đường dẫn, owner, group và mode có đúng không.
- Thay đổi port, endpoint, DNS, chứng thư hoặc policy có phù hợp không.
- Host nào có diff khác host đại diện.
- Task nào bị skip trong check mode và task sau có phụ thuộc vào nó không.
- Diff/log có chứa bí mật không.
- Có bước validate và rollback không.

Giữa thời điểm review và deploy, trạng thái host có thể thay đổi. Hãy giữ cùng commit, inventory và variables đã được phê duyệt; sau deploy phải health check và xác minh trạng thái thật.

## 9. Thực hành trên localhost: review template

Lab tạo thư mục riêng dưới home người dùng và dùng `ansible.builtin.template`. Không cần quyền root.

### Bước 1 — Tạo template

```bash
mkdir -p ~/ansible-diff-lab/templates ~/ansible-diff-lab/output
cd ~/ansible-diff-lab

cat > templates/app.conf.j2 <<'EOF'
[server]
listen_port = {{ app_port }}
workers = {{ app_workers }}

[logging]
level = {{ log_level }}
EOF
```

### Bước 2 — Tạo playbook

```bash
cat > review.yml <<'EOF'
---
- name: Review template tren localhost
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    app_port: 8443
    app_workers: 4
    log_level: info
  tasks:
    - name: Render app config
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: "{{ playbook_dir }}/output/app.conf"
        mode: "0644"
EOF
```

### Bước 3 — Kiểm tra và xem diff dự kiến

```bash
ansible-playbook -i 'localhost,' review.yml --syntax-check
ansible-playbook -i 'localhost,' review.yml --check --diff
```

Lần đầu, file đích chưa tồn tại nên diff dự kiến có thể hiển thị toàn bộ nội dung mới. Check mode không tạo file thật. Kiểm tra:

```bash
test ! -e output/app.conf && echo "Check mode: file chua duoc tao"
```

### Bước 4 — Tạo file thật rồi xem diff khi thay đổi

```bash
ansible-playbook -i 'localhost,' review.yml
```

Đổi `app_port` từ 8443 thành 9443 trong playbook, sau đó:

```bash
ansible-playbook -i 'localhost,' review.yml --check --diff
grep '^listen_port' output/app.conf
```

Diff dự kiến cho thấy cổng đổi từ 8443 sang 9443; lệnh grep vẫn hiển thị 8443 vì check mode chưa sửa file.

### Bước 5 — Áp dụng sau review

```bash
ansible-playbook -i 'localhost,' review.yml
grep '^listen_port' output/app.conf
```

Kết quả sau chạy thật phải là 9443. Chạy lại lần nữa để quan sát idempotency; nếu nội dung và metadata không đổi, task template thường báo `ok`.

### Bước 6 — Tắt diff cho task

Thêm `diff: false` vào task template, đổi `app_workers` từ 4 thành 6 và chạy `--check --diff`. Task có thể vẫn báo dự kiến changed, nhưng before/after bị ẩn. Chỉ thử với file lab không chứa dữ liệu nhạy cảm.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Chạy `--diff` nhưng file vẫn thay đổi | `--diff` không phải check mode. | Dùng `--check --diff` để review dự kiến. |
| Không có before/after | Module không hỗ trợ diff hoặc không có thay đổi. | Kiểm tra thuộc tính diff mode và task status. |
| Task changed nhưng diff trống | Module báo changed nhưng không cung cấp diff nội dung. | Dùng kiểm tra riêng, output module hoặc test ứng dụng. |
| Diff quá dài | Chạy trên quá nhiều host hoặc tệp lớn. | Dùng `--limit`, review từng nhóm. |
| Diff hiển thị token/mật khẩu | Secret nằm trong nội dung file. | Đặt `diff: false`, cân nhắc `no_log: true`, dùng Vault. |
| Dòng secret bị lộ dù đã xóa | Diff hiển thị nội dung cũ với dấu trừ. | Che toàn bộ diff của task nhạy cảm. |
| Check mode bỏ qua command/shell | Module chỉ hỗ trợ một phần hoặc không dự đoán được. | Không suy luận từ task skip; thử staging. |
| Task sau lỗi vì file chưa tồn tại | Task trước chỉ dự kiến tạo file. | Tách giai đoạn hoặc kiểm thử trong lab. |
| Diff khác giữa các host | Variables hoặc trạng thái hiện tại khác nhau. | Review các host/nhóm biến khác nhau. |
| `diff: false` nhưng vẫn lộ token ở arguments | Chỉ tắt diff, chưa ẩn result/arguments. | Dùng `no_log: true` và không debug secret. |
| File đúng diff nhưng ứng dụng không chạy | Diff không xác minh cú pháp/ngữ nghĩa ứng dụng. | Validate theo ứng dụng trước reload. |

## 11. Checklist review

1. Đã xác định đúng inventory, play và host bằng `--list-hosts` chưa?
2. Đã dùng `--check --diff` thay vì chỉ `--diff` khi mục tiêu là dry run chưa?
3. Các module có hỗ trợ check mode và diff mode không?
4. Đã phân biệt task changed với task có diff nội dung chưa?
5. Đã xem thay đổi port, endpoint, quyền, certificate và authentication chưa?
6. File cũ hoặc mới có secret hay dữ liệu cá nhân không?
7. Task nhạy cảm đã có `diff: false` hoặc `no_log: true` phù hợp chưa?
8. Đã giới hạn `--limit` và kiểm tra các nhóm host khác nhau chưa?
9. Các task phụ thuộc file vừa tạo có chạy được trong check mode không?
10. Đã có validate, phê duyệt, deploy thật và health check chưa?

## 12. Câu hỏi tự kiểm tra

1. Khác biệt giữa `--diff` và `--check --diff` là gì?
2. Ký hiệu `-` và `+` trong unified diff biểu diễn nội dung nào?
3. Vì sao một task báo changed nhưng không tạo diff?
4. Tại sao check mode có thể làm task sau thiếu file hoặc registered result?
5. Module nào phù hợp để review template?
6. `diff: false` khác `no_log: true` thế nào?
7. Vì sao dòng secret bị xóa vẫn có thể lộ trong diff?
8. Tại sao nên dùng `--limit` khi review inventory lớn?
9. Diff đúng có chứng minh ứng dụng khởi động được không?
10. Sau khi phê duyệt, cần làm gì để xác minh thay đổi được áp dụng?

**Gợi ý:** (1) `--diff` chạy bình thường và có thể thay đổi hệ thống; `--check --diff` dự đoán với module hỗ trợ. (2) `-` là nội dung cũ, `+` là nội dung mới. (3) Module có thể không hỗ trợ diff. (4) Check mode không áp dụng file dự kiến và module có thể bị skip. (5) `ansible.builtin.template`. (6) `diff: false` chỉ ẩn diff, `no_log` ẩn output task rộng hơn. (7) Dòng cũ vẫn xuất hiện với dấu `-`. (8) Giảm output và tập trung review. (9) Không, cần validate/test ứng dụng. (10) Chạy deploy thật theo phạm vi duyệt rồi kiểm tra file, service và health.

## Tài liệu tham khảo

- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Playbook keywords: diff](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — `ansible.builtin.template` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — `ansible.builtin.copy` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html)
- [Ansible — Logging output and protecting sensitive data](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html)
