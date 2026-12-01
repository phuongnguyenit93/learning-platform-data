# Định nghĩa thay đổi bằng changed_when mà không che giấu trạng thái thực

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích trạng thái `changed` của Ansible và phân biệt thay đổi thực tế với cách task báo cáo thay đổi.
- Dùng `changed_when` để phân loại kết quả của module, nhất là `command` và `shell`.
- Chọn giữa `changed_when: false`, `changed_when: true` và biểu thức dựa trên `rc`, `stdout` hoặc dữ liệu `register`.
- Hiểu ảnh hưởng của changed tới recap, handler `notify` và việc đánh giá idempotence.
- Phân biệt `changed_when` với `failed_when`, `creates`, `removes` và check mode.
- Thiết kế hợp đồng output ổn định, kiểm thử nhiều trạng thái và giữ bằng chứng triển khai trung thực.

## 1. Ý nghĩa của trạng thái changed

Khi một task chạy, Ansible thường phân loại kết quả thành `ok`, `changed`, `failed`, `skipped` hoặc `unreachable`. Trạng thái này được tổng hợp vào recap theo từng host và giúp người vận hành biết task nào đã tác động, task nào không cần đổi và nơi nào gặp lỗi.

Các module quản lý trạng thái như `ansible.builtin.file`, `copy`, `template`, `apt` hoặc `service` thường tự so sánh trạng thái hiện tại với trạng thái mong muốn. Ví dụ, module `file` tạo một thư mục chưa có thường báo `changed`; khi thư mục đã tồn tại với thuộc tính đúng, lần chạy tiếp theo thường báo `ok`.

Với `ansible.builtin.command`, Ansible chỉ gọi một chương trình và nhận kết quả. Nó không tự hiểu toàn bộ tác dụng phụ của chương trình. Một lệnh có thể sửa file hoặc cập nhật database nhưng module không biết liệu trạng thái có thật sự đổi hay không, trừ khi có điều kiện/guard cung cấp thêm thông tin.

**`changed_when` định nghĩa khi nào Ansible phân loại task là changed.** Nó ảnh hưởng tới báo cáo task và handler được notify; nó không làm chương trình thay đổi ít hơn, không hoàn tác tác dụng phụ và không tự xác minh hệ thống đã đạt trạng thái mong muốn.

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Hành vi thực tế | Chương trình đã làm gì trên host? | Tạo file, migrate database, cập nhật cấu hình |
| Báo cáo Ansible | Task được tính là changed hay ok? | Dựa vào module hoặc điều kiện `changed_when` |

Một task có thể thật sự sửa hệ thống nhưng báo `ok` nếu bị ép `changed_when: false`. Ngược lại, lệnh chỉ đọc có thể báo `changed` liên tục nếu bị ép `changed_when: true`. Cả hai đều làm sai bằng chứng vận hành.

## 2. Cú pháp và cách đánh giá changed_when

Khai báo `changed_when` trực tiếp trong task:

```yaml
- name: Đồng bộ cấu hình ứng dụng
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - sync-config
  register: sync_result
  changed_when: sync_result.rc == 0 and 'updated' in sync_result.stdout
```

Biểu thức ví dụ yêu cầu cả hai điều kiện: chương trình thành công và stdout chứa chuỗi `updated`. Chỉ dùng logic này nếu chương trình bảo đảm output có ý nghĩa và ổn định.

### 2.1. Điều kiện đơn

```yaml
changed_when: result.rc == 0
```

Task được đánh dấu changed khi mã thoát bằng 0. Đây chỉ hợp lý nếu hợp đồng chương trình quy định **mọi lần trả rc 0 đều có nghĩa là đã áp dụng thay đổi**. Với lệnh validation cũng trả 0 khi thành công nhưng không sửa dữ liệu, điều kiện này sẽ phân loại sai.

### 2.2. Nhiều điều kiện

```yaml
changed_when:
  - result.rc == 0
  - "'updated' in result.stdout"
```

Danh sách biểu thức trong `changed_when` được kết hợp bằng **AND**. Nếu muốn OR, viết rõ trong một biểu thức:

```yaml
changed_when: result.rc == 0 and ('created' in result.stdout or 'updated' in result.stdout)
```

Không suy ra OR chỉ vì điều kiện được xuống dòng.

### 2.3. So khớp chuỗi hoặc regex

Có thể dùng phép `in`:

```yaml
changed_when: "'configuration updated' in result.stdout"
```

Hoặc test regex:

```yaml
changed_when: result.stdout is search('updated [0-9]+ records')
```

Chỉ dùng chuỗi/regex khi output phản ánh sự thay đổi thật. Một dòng log có chữ `updated` có thể xuất hiện cả khi chương trình chỉ kiểm tra hoặc báo lại trạng thái cũ. Nếu output thay đổi theo phiên bản, locale hoặc cờ chạy, biểu thức có thể đánh giá sai.

## 3. Khi nào dùng changed_when: false?

Các task chỉ đọc trạng thái thường nên báo `changed_when: false`:

```yaml
- name: Đọc phiên bản kernel
  ansible.builtin.command:
    argv:
      - /usr/bin/uname
      - -r
  register: kernel_result
  changed_when: false

- name: Hiển thị kernel của managed node
  ansible.builtin.debug:
    msg: "{{ inventory_hostname }} đang chạy {{ kernel_result.stdout }}"
```

`uname -r` chỉ đọc thông tin, không sửa hệ thống. `changed_when: false` giúp recap thể hiện đúng bản chất read-only của task.

Các tình huống phù hợp khác:

- Đọc phiên bản chương trình hoặc kernel.
- Kiểm tra cú pháp cấu hình chỉ đọc.
- Kiểm tra trạng thái service bằng lệnh truy vấn.
- Đọc thông tin chẩn đoán như route hoặc disk usage.
- Gọi health endpoint có hợp đồng chỉ đọc và không tạo tác dụng phụ.

### 3.1. Không dùng false để che thao tác có tác dụng phụ

Ví dụ không phù hợp:

```yaml
- name: Chạy migration database
  ansible.builtin.command:
    argv:
      - /usr/local/bin/db-admin
      - migrate
  changed_when: false
```

Nếu lệnh thêm bảng, cập nhật schema hoặc sửa dữ liệu, task vẫn có thể báo `ok` dù hệ thống đã đổi. Điều này làm recap và audit hiểu sai kết quả.

Không đặt false chỉ để làm recap gọn, tránh handler chạy, che lệnh chạy lặp hoặc làm pipeline dễ pass review. Nếu chương trình có tác dụng phụ, cần xác định cách nhận biết thay đổi; nếu không thể biết đáng tin cậy, hãy cải thiện công cụ hoặc dùng module chuyên biệt.

## 4. Khi nào dùng changed_when: true?

`changed_when: true` đánh dấu task changed mỗi lần task thực thi thành công theo flow của task, bất kể output:

```yaml
- name: Phát hành một sự kiện triển khai mới
  ansible.builtin.command:
    argv:
      - /usr/local/bin/auditctl
      - publish-deployment-event
  changed_when: true
```

Ví dụ chỉ hợp lý nếu mỗi lần gọi thật sự tạo một sự kiện mới và hành động đó được xem là thay đổi theo thiết kế. Không dùng true cho lệnh đọc, validation hoặc task cần báo ok khi trạng thái đã đúng.

Với lệnh có tác dụng phụ nhưng không cho biết trạng thái, true có thể trung thực hơn false, nhưng vẫn không giải quyết tính lặp lại. Cần cân nhắc marker, API trạng thái hoặc module chuyên biệt.

| Loại task | Chính sách thường phù hợp |
| --- | --- |
| Đọc thông tin, không sửa trạng thái | `false` |
| Validate cấu hình chỉ đọc | `false` |
| CLI xác nhận created/updated theo hợp đồng ổn định | Điều kiện theo output và rc |
| Mỗi lần chạy tạo một sự kiện mới theo thiết kế | `true` hoặc biểu thức tương đương |
| Không rõ chương trình có thay đổi không | Xác định hợp đồng; không đoán |

## 5. Thiết kế hợp đồng output ổn định

Nếu đội phát triển sở hữu CLI, hãy thiết kế output phục vụ automation thay vì buộc Ansible đoán từ log tự do.

Ví dụ hợp đồng:

- Exit code `0`: lệnh thành công.
- Exit code khác `0`: lệnh không hoàn tất.
- stdout có `changed=true` khi có cập nhật.
- stdout có `changed=false` khi trạng thái đã phù hợp.
- stderr chỉ dùng chẩn đoán, không chứa bí mật.

Task tương ứng:

```yaml
- name: Reconcile cấu hình
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - reconcile
      - --format
      - key-value
  register: reconcile_result
  changed_when: reconcile_result.rc == 0 and 'changed=true' in reconcile_result.stdout
```

Nếu CLI hỗ trợ JSON, hợp đồng có thể là:

```json
{
  "ok": true,
  "changed": false,
  "revision": "a1b2c3"
}
```

Task có thể parse JSON khi stdout chỉ chứa một JSON object hợp lệ:

```yaml
- name: Reconcile với output JSON
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - reconcile
      - --json
  register: reconcile_result
  changed_when: (reconcile_result.stdout | from_json).changed | bool
```

Task command mặc định thất bại khi chương trình trả mã lỗi khác 0, nên thường sẽ dừng trước khi đánh giá output như JSON. Tuy nhiên, cần xác thực schema nếu thiếu khóa hoặc JSON không đúng định dạng; không được mặc định mọi stdout đều parse được. Không in secrets vào stdout/stderr.

**Không dùng một chuỗi log tình cờ làm API.** Output phục vụ automation phải ổn định giữa phiên bản, locale và môi trường.

## 6. register, rc và trạng thái task

`register` lưu result object. Với command, các trường thường gặp gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `rc` | Mã thoát chương trình; quy ước phổ biến `0` là thành công |
| `stdout` | Dữ liệu standard output |
| `stderr` | Dữ liệu standard error |
| `cmd` | Lệnh/đối số Ansible ghi nhận |
| `start`/`end`/`delta` | Thông tin thời gian khi được cung cấp |
| `changed` | Trạng thái changed do Ansible phân loại |
| `failed`/`skipped` | Trạng thái thất bại/bỏ qua |

Ví dụ validation:

```yaml
- name: Kiểm tra cấu hình ứng dụng
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - validate
      - --config
      - /etc/myapp/config.yml
  register: validation_result
  changed_when: false
```

`changed_when: false` chỉ nói lệnh validation không tạo thay đổi. Nếu chương trình trả mã thoát khác 0, command vẫn thường bị đánh dấu failed theo quy tắc mặc định. Đây là điểm quan trọng: **changed_when không thay thế failed_when**.

### 6.1. Xử lý mã thoát đặc biệt có chủ đích

Một số chương trình dùng mã thoát khác 0 cho trạng thái “không tìm thấy”, không nhất thiết là lỗi hệ thống. Ví dụ `pgrep` trên Linux thường trả `0` nếu tìm thấy process, `1` nếu không tìm thấy và mã khác cho lỗi:

```yaml
- name: Kiểm tra tiến trình myapp
  ansible.builtin.command:
    argv:
      - /usr/bin/pgrep
      - -x
      - myapp
  register: process_probe
  changed_when: false
  failed_when: process_probe.rc not in [0, 1]

- name: Yêu cầu tiến trình phải tồn tại
  ansible.builtin.assert:
    that:
      - process_probe.rc == 0
    fail_msg: "Không tìm thấy tiến trình myapp"
```

Task đầu cho phép cả trạng thái có và không có process để task sau diễn giải. Task assert mới quyết định trạng thái thiếu process có chấp nhận được không. Nếu `rc=2` hoặc mã khác xuất hiện, task đầu thất bại ngay.

Không dùng `failed_when: false` rộng rãi nếu không có nhánh xử lý kết quả. Khi tắt điều kiện failed, phải có assert/fail hoặc luồng nghiệp vụ rõ để tránh tiếp tục trên host chưa xác định trạng thái.

## 7. changed_when ảnh hưởng đến handler

Handler thường được gọi khi task notify được đánh dấu changed:

```yaml
tasks:
  - name: Kết xuất cấu hình Nginx
    ansible.builtin.template:
      src: nginx.conf.j2
      dest: /etc/nginx/nginx.conf
      owner: root
      group: root
      mode: "0644"
    notify: Reload nginx

handlers:
  - name: Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
```

Khi template đổi nội dung/metadata, module thường báo changed và notify handler. Khi file đã đúng, task báo ok và handler không cần chạy.

Nếu ép `changed_when: false` trên task template, handler có thể không chạy dù file vừa được cập nhật. Nếu ép `true` mọi lần, handler có thể chạy không cần thiết ở mỗi lượt triển khai.

Với command dùng công cụ nội bộ để cập nhật cấu hình:

```yaml
- name: Đặt log level qua CLI
  ansible.builtin.command:
    argv:
      - /usr/local/bin/myappctl
      - set-log-level
      - warning
  register: config_update
  changed_when: config_update.rc == 0 and 'updated' in config_update.stdout
  notify: Reload myapp

handlers:
  - name: Reload myapp
    ansible.builtin.service:
      name: myapp
      state: reloaded
```

Chỉ áp dụng nếu CLI có hợp đồng output ổn định và từ `updated` thực sự phản ánh cấu hình đã đổi. Nếu không có tín hiệu đáng tin cậy, hãy cải thiện giao diện CLI hoặc dùng module khác; đừng tạo notify dựa trên log ngẫu nhiên.

## 8. changed_when không tạo idempotence

Idempotence nghĩa là lặp lại cùng playbook trong cùng điều kiện không tiếp tục tạo thay đổi không cần thiết sau khi trạng thái mong muốn đã đạt.

`changed_when` chỉ phân loại kết quả, không kiểm soát tác dụng phụ:

- Command thêm một dòng vào file mỗi lần: đặt false không ngăn file tăng dòng.
- Command chạy migration mỗi lần: đặt false không làm migration chỉ chạy một lần.
- Command chỉ đọc: đặt true không tạo thay đổi thực, chỉ làm recap sai.
- Command có `creates`: có thể bỏ qua khi marker tồn tại, nhưng marker không xác minh nội dung/phiên bản artifact.

Phân biệt các cơ chế:

| Cơ chế | Vai trò |
| --- | --- |
| `file`/`copy`/`template`/`apt`/`service` | So sánh và đưa hệ thống về trạng thái mong muốn |
| `creates`/`removes` | Guard command theo sự tồn tại của đường dẫn |
| `changed_when` | Phân loại task thành changed hoặc ok |
| `assert`/validator/health check | Xác minh điều kiện và hậu quả cần đạt |
| Handler | Phản ứng khi task báo changed |

Một recap toàn `ok` do ép mọi task về false không chứng minh hệ thống ổn định. Nó có thể che thay đổi và khiến đội vận hành mất khả năng kiểm tra bằng chứng.

## 9. Check mode và changed_when

`ansible-playbook --check` yêu cầu Ansible mô phỏng. Hành vi tùy module:

- Module hỗ trợ check mode có thể dự đoán thay đổi.
- Command không có `creates`/`removes` thường bị bỏ qua vì Ansible không biết tác dụng phụ nếu không chạy lệnh.
- Có guard, Ansible có thể kiểm tra đường dẫn để dự đoán task chạy hay skip; chương trình vẫn không được thực thi.
- `changed_when` không làm command được chạy trong check mode, cũng không tạo output giả cho task sau.

Ví dụ:

```yaml
- name: Tạo artifact khi chưa tồn tại
  ansible.builtin.command:
    argv:
      - /usr/local/bin/build-artifact
      - --output
      - /opt/myapp/artifact.tar
    creates: /opt/myapp/artifact.tar
```

Trong check mode, Ansible có thể kiểm tra file artifact hiện có hay chưa, nhưng nếu file chưa tồn tại, chương trình build thật không chạy và artifact không được tạo. Task sau phụ thuộc output mới sẽ không có cùng dữ liệu như lần chạy thật.

Không dùng check mode làm bằng chứng duy nhất cho changed semantics. Hãy thử trên staging, đọc output thực và xác minh artifact.

## 10. Thực hành: CLI trả JSON với tín hiệu changed rõ ràng

Giả định tổ chức có CLI nội bộ `myappctl` với hợp đồng:

- `myappctl reconcile --json` trả một JSON object.
- `changed: true` khi cấu hình được cập nhật.
- `changed: false` khi cấu hình đã phù hợp.
- Exit code `0` là thành công; mã khác là lỗi.
- stdout không chứa secrets hoặc log phụ.

Playbook minh họa:

```yaml
---
- name: Reconcile cấu hình demo
  hosts: app
  gather_facts: false
  become: true

  tasks:
    - name: Chạy reconcile
      ansible.builtin.command:
        argv:
          - /usr/local/bin/myappctl
          - reconcile
          - --json
      register: reconcile_result
      changed_when: (reconcile_result.stdout | from_json).changed | bool

    - name: Xác nhận lệnh đã hoàn tất
      ansible.builtin.assert:
        that:
          - reconcile_result.rc == 0

    - name: Ghi nhận revision
      ansible.builtin.debug:
        msg: "Revision {{ (reconcile_result.stdout | from_json).revision }}"
      changed_when: false
```

Đây là **CLI giả định**, không phải chương trình có sẵn. Muốn dùng thật, cần triển khai đúng hợp đồng, kiểm tra JSON schema và bảo đảm stdout chỉ chứa JSON. Nếu JSON lỗi định dạng hoặc thiếu khóa, biểu thức parse có thể thất bại; đó là lỗi cần phát hiện và xử lý rõ, không tự đổi thành ok.

Kết quả dự kiến theo hợp đồng:

| Trạng thái ứng dụng | JSON/exit code | Trạng thái task |
| --- | --- | --- |
| Cấu hình lệch và được cập nhật | rc 0, `changed: true` | changed |
| Cấu hình đã đúng | rc 0, `changed: false` | ok |
| CLI thất bại | rc khác 0 | failed theo mặc định |
| JSON sai hoặc thiếu khóa | Không parse/đánh giá được | task thất bại, cần chẩn đoán |

Bảng mô tả hành vi kỳ vọng, không phải kết quả chạy trên hạ tầng thật. Nếu tool trả `changed: true` nhưng không tác động, cần sửa contract ở CLI hoặc bổ sung kiểm chứng.

## 11. Thiết kế kiểm thử changed_when

Một biểu thức changed cần được thử với ít nhất các trường hợp:

1. **Có thay đổi:** chương trình thật sự cập nhật trạng thái và task báo changed.
2. **Không thay đổi:** trạng thái đã đúng, task báo ok.
3. **Lỗi chương trình:** mã thoát khác 0 dẫn tới failed hoặc nhánh xử lý lỗi đã định.
4. **Output không hợp lệ:** parser/regex không khớp; không mặc định im lặng thành ok khi trạng thái chưa xác định.
5. **Chạy lại:** sau khi đạt trạng thái, lượt thứ hai không có changed không cần thiết.
6. **Nhiều host:** mỗi host có dữ liệu riêng; kết quả host này không bị suy diễn sang host khác.
7. **Handler:** handler chạy khi task thật sự đổi và không chạy khi task ok.

Có thể dùng môi trường staging có thể khôi phục hoặc CLI mẫu kiểm soát output. Tránh thử bằng cách làm thay đổi trực tiếp production. Đối với task ghi file, kiểm tra thêm nội dung, metadata và ứng dụng sau khi áp dụng.

## 12. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| File đổi nhưng task báo ok | Ép `changed_when: false` không đúng | Gỡ false hoặc định nghĩa tín hiệu thay đổi đúng |
| Task đọc thông tin luôn báo changed | Không khai báo ngữ nghĩa read-only cho command | Dùng `changed_when: false` |
| Handler không chạy dù file mới được ghi | Task bị ép false | Để module template/copy tự báo hoặc định nghĩa điều kiện đúng |
| Handler chạy mọi lần | `changed_when: true` vô điều kiện | Dựa trên tín hiệu thay đổi thực |
| CLI cập nhật nhưng task báo ok | Condition chỉ kiểm tra sai trường hoặc output thay đổi | Xác minh contract/rc/output |
| Task báo changed dù CLI không cập nhật | Condition chỉ kiểm tra `rc == 0` | Kiểm tra trường báo changed |
| Lỗi command bị che | `failed_when: false` hoặc `ignore_errors` quá rộng | Chấp nhận đúng mã lỗi và có assert/fail |
| JSON không parse được | stdout có log phụ hoặc schema thay đổi | Tách log ra stderr, xác thực schema |
| Lần nào cũng changed | Tác dụng phụ lặp lại hoặc dữ liệu không ổn định | Kiểm tra timestamp, revision và idempotence |
| Check mode khác lần chạy thật | Command bị skip hoặc chỉ dự đoán theo marker | Hiểu giới hạn, kiểm thử trên staging |
| Recap không phản ánh thay đổi | Ép changed/ok để đạt màu hoặc số liệu mong muốn | Bỏ điều kiện che giấu và giữ bằng chứng trung thực |

## 13. Bài tập tự kiểm tra

**Bài 1 — Lệnh chỉ đọc.** Task chạy `uname -r` để lấy kernel release. Vì sao `changed_when: false` phù hợp? Có cần đặt `failed_when: false` không?

**Bài 2 — Command có thay đổi.** CLI trả `rc=0` và stdout là `No changes required` hoặc `Configuration updated`. Viết điều kiện để chỉ báo changed ở trường hợp thứ hai. Nêu giới hạn của so khớp chuỗi.

**Bài 3 — Phân biệt changed và failed.** Một command trả `rc=2`, task có `changed_when: false`. Task có nhất thiết thành công không? Giải thích.

**Bài 4 — Handler.** Một task `template` cập nhật Nginx và notify handler reload. Điều gì xảy ra nếu task bị ép `changed_when: false`?

**Bài 5 — Hợp đồng JSON.** CLI trả object có khóa `ok` và `changed`. Viết condition changed hợp lý và nêu cách xử lý nếu JSON sai định dạng/thiếu khóa.

**Bài 6 — Mã lỗi đặc biệt.** Một lệnh trả `rc=1` khi service inactive, `rc=2` khi lỗi thực thi. Nêu cách cho phép đọc hai trạng thái nhưng chặn rollout ở rc=2.

**Bài 7 — Check mode.** Vì sao `changed_when` không làm command chạy trong check mode? Vai trò của `creates`/`removes` là gì?

**Bài 8 — Idempotence.** Command thêm một dòng vào file mỗi lần chạy nhưng đặt `changed_when: false`. Hệ thống có idempotent không? Phân biệt tác động thực tế và báo cáo.

**Gợi ý đối chiếu:** (1) Lệnh chỉ đọc nên false; lỗi command vẫn failed theo mặc định. (2) kiểm tra rc thành công và chuỗi “Configuration updated”; output phải ổn định. (3) changed_when chỉ quyết định changed; rc khác 0 vẫn có thể làm command failed. (4) handler có thể không được notify dù file đã đổi. (5) parse JSON, kiểm tra rc/schema/khóa; parse failure phải được xử lý rõ. (6) cho phép rc 0/1 để đọc trạng thái, assert hoặc fail ở rc 2. (7) check mode mô phỏng; guard chỉ cung cấp thông tin tồn tại đường dẫn. (8) không idempotent vì file vẫn bị thêm dòng, dù báo cáo sai thành ok.

## Tổng kết

`changed_when` định nghĩa **cách Ansible báo cáo một task đã thay đổi**, đặc biệt hữu ích với `command`/`shell` mà module không biết rõ tác dụng phụ. Dùng false cho thao tác chỉ đọc, dùng điều kiện dựa trên output hoặc trạng thái đáng tin cậy cho lệnh có thay đổi, và chỉ dùng true khi mỗi lần chạy thật sự tạo một sự kiện thay đổi theo thiết kế. Không dùng `changed_when` để che lỗi hoặc giấu sửa đổi; phân biệt nó với `failed_when`, check mode và cơ chế bảo đảm trạng thái như module chuyên biệt hoặc `creates`/`removes`. Khi kết hợp hợp đồng output ổn định, kiểm thử nhiều lần chạy, handler và xác minh hậu điều kiện, đội DevOps sẽ có báo cáo thay đổi trung thực và vận hành playbook Ansible nhất quán hơn trên nhiều máy.
