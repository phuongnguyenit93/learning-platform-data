# Định nghĩa điều kiện thất bại bằng failed_when

Ansible xác định một task thành công hay thất bại dựa trên kết quả module và các quy tắc đánh giá của task. Với những module quản lý trạng thái như `copy`, `file`, `service`, kết quả thường khá rõ. Nhưng khi gọi chương trình bằng `ansible.builtin.command` hoặc `ansible.builtin.shell`, mã thoát, stdout và stderr có thể mang ý nghĩa nghiệp vụ riêng. Một chương trình trả mã thoát khác 0 đôi khi biểu thị dữ liệu chưa sẵn sàng hoặc một tình trạng có thể chấp nhận; ngược lại, chương trình trả mã 0 vẫn có thể in ra thông báo mà hệ thống của bạn quy định là lỗi.

Từ khóa **`failed_when`** cho phép định nghĩa điều kiện để Ansible đánh dấu task là thất bại sau khi module trả kết quả. Bạn có thể dựa trên `rc`, `stdout`, `stderr`, biến `register` hoặc những thuộc tính mà module cung cấp.

Bài học thuộc chương **Xử lý lỗi** của module Ansible về tự động hóa cấu hình hạ tầng. Mục tiêu là viết điều kiện thất bại chính xác, phân biệt lỗi kỹ thuật với trạng thái nghiệp vụ được chấp nhận, tránh vô tình che lỗi và phối hợp đúng với `changed_when`, `block/rescue`, `ignore_errors`, `until` cùng quy trình kiểm tra thay đổi.

## 1. failed_when giải quyết vấn đề gì?

Theo mặc định, nhiều module thực thi lệnh như `ansible.builtin.command` và `ansible.builtin.shell` xem mã thoát khác 0 là lỗi. Ví dụ:

```yaml
- name: Kiem tra mot file co ton tai hay khong
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - /tmp/app.ready
```

Nếu file không tồn tại, chương trình `test` trả mã thoát 1. Theo quy tắc mặc định của module command, task có thể bị đánh dấu failed. Nhưng trong một quy trình kiểm tra, "file chưa có" có thể là trạng thái dự kiến mà playbook cần ghi nhận và xử lý tiếp.

`failed_when` cho phép nói rõ mã thoát nào thực sự là lỗi:

```yaml
- name: Kiem tra file co ton tai
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - /tmp/app.ready
  register: ready_check
  changed_when: false
  failed_when: ready_check.rc not in [0, 1]
```

Task chấp nhận cả `rc=0` (file tồn tại) và `rc=1` (file không tồn tại). Những mã thoát khác vẫn là lỗi. Task luôn được đánh giá không changed vì đây là thao tác kiểm tra.

**Ý nghĩa quan trọng:** `failed_when` không sửa kết quả gốc của chương trình, không biến lỗi hệ điều hành thành thành công về mặt kỹ thuật và không thay đổi trạng thái tài nguyên. Nó định nghĩa cách Ansible phân loại kết quả task theo quy tắc mà bạn cung cấp. Vì thế, điều kiện phải phản ánh chính xác hợp đồng của chương trình và yêu cầu nghiệp vụ.

## 2. Cú pháp cơ bản của failed_when

### 2.1. So sánh mã thoát rc

Ví dụ, chỉ chấp nhận mã thoát 0:

```yaml
- name: Chay lenh kiem tra
  ansible.builtin.command:
    argv:
      - /usr/local/bin/check-config
  register: config_check
  failed_when: config_check.rc != 0
```

Với `command` thông thường, quy tắc này gần với hành vi mặc định. Tuy nhiên, viết rõ điều kiện có ích khi bạn cần thay đổi cách phân loại hoặc khi người review cần thấy mã thoát được chấp nhận.

Nếu chương trình quy ước:

- `0`: kiểm tra đạt.
- `2`: tìm thấy cấu hình chưa áp dụng, có thể xử lý tiếp.
- Mọi giá trị khác: lỗi thực thi hoặc lỗi dữ liệu.

Có thể viết:

```yaml
- name: Kiem tra trang thai ung dung
  ansible.builtin.command:
    argv:
      - /usr/local/bin/appctl
      - check
  register: app_check
  failed_when: app_check.rc not in [0, 2]
  changed_when: false
```

Chỉ dùng danh sách mã thoát như trên khi tài liệu của `appctl` thực sự quy định ý nghĩa đó. Không tự coi mọi mã khác 0 là có thể chấp nhận.

### 2.2. Dựa trên stdout hoặc stderr

Một số công cụ trả mã 0 nhưng ghi thông báo lỗi nghiệp vụ vào stdout/stderr. Có thể bổ sung tiêu chí:

```yaml
- name: Kiem tra ket qua validation
  ansible.builtin.command:
    argv:
      - /usr/local/bin/validate-deployment
      - --report
  register: validation
  failed_when: "'VALIDATION_ERROR' in validation.stdout"
  changed_when: false
```

Hoặc kiểm tra stderr:

```yaml
- name: Kiem tra canh bao nghiem trong
  ansible.builtin.command:
    argv:
      - /usr/local/bin/app-health
  register: health_result
  failed_when: "'CRITICAL' in health_result.stderr"
  changed_when: false
```

Các chuỗi `VALIDATION_ERROR` và `CRITICAL` là ví dụ. Chỉ áp dụng nếu chương trình có hợp đồng output ổn định. Một số chương trình ghi cảnh báo bình thường ra stderr; không nên mặc định mọi nội dung stderr đều là lỗi.

### 2.3. Dùng nhiều điều kiện

Có thể đặt biểu thức trực tiếp:

```yaml
failed_when: result.rc != 0 or 'FATAL' in result.stderr
```

Điều kiện trên đánh dấu thất bại khi **một trong hai** tình huống xảy ra: mã thoát khác 0 hoặc stderr chứa chuỗi `FATAL`.

Khi biểu thức dài, dùng YAML folded scalar để dễ đọc:

```yaml
- name: Kiem tra deployment
  ansible.builtin.command:
    argv:
      - /usr/local/bin/deploy-check
  register: deploy_check
  failed_when: >-
    deploy_check.rc not in [0, 2]
    or 'FATAL' in deploy_check.stderr
  changed_when: false
```

Cú pháp này vẫn là **một biểu thức Boolean**. Ansible đánh giá toàn bộ biểu thức để quyết định task failed hay không.

## 3. List trong failed_when dùng AND, không phải OR

Đây là điểm rất dễ viết sai khi chuyển logic từ ngôn ngữ lập trình sang YAML.

Khi đặt `failed_when` dưới dạng **danh sách điều kiện**, Ansible nối các điều kiện bằng logic **AND**: tất cả điều kiện trong danh sách phải đúng thì task mới bị đánh dấu failed.

Ví dụ:

```yaml
- name: Kiem tra hai dau hieu loi
  ansible.builtin.command:
    argv:
      - /usr/local/bin/app-check
  register: app_check
  failed_when:
    - app_check.rc != 0
    - "'FATAL' in app_check.stderr"
```

Logic thực tế:

```text
failed = (rc != 0) AND ('FATAL' có trong stderr)
```

Nghĩa là nếu mã thoát khác 0 nhưng không có `FATAL`, task **không** bị đánh dấu failed bởi biểu thức này. Nếu ý định của bạn là chỉ cần một dấu hiệu cũng đủ thất bại, hãy viết OR trong **một biểu thức**:

```yaml
- name: Loi neu co mot trong hai dau hieu
  ansible.builtin.command:
    argv:
      - /usr/local/bin/app-check
  register: app_check
  failed_when: >-
    app_check.rc != 0
    or 'FATAL' in app_check.stderr
```

| Cách viết | Logic | Khi nào failed? |
| --- | --- | --- |
| `failed_when: cond_a or cond_b` | OR | Một trong hai điều kiện đúng |
| `failed_when: [cond_a, cond_b]` | AND | Cả hai điều kiện đều đúng |
| `failed_when: cond_a and cond_b` | AND | Cả hai điều kiện đều đúng |

Nếu có nhiều hơn hai điều kiện, hãy viết theo logic nghiệp vụ và có thể thêm ngoặc để làm rõ thứ tự:

```yaml
failed_when: >-
  (check.rc not in [0, 2])
  or ('FATAL' in check.stderr)
  or ('CONFIG_INVALID' in check.stdout)
```

Không dùng danh sách YAML chỉ vì biểu thức dài rồi kỳ vọng nó có nghĩa OR. Hãy kiểm tra kỹ **AND/OR** trước khi đưa điều kiện vào playbook.

## 4. Dùng register để đọc kết quả của module

`register` lưu kết quả task vào một biến. `failed_when` có thể tham chiếu biến đó để quyết định trạng thái task.

Ví dụ:

```yaml
- name: Kiem tra endpoint noi bo
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    return_content: true
  register: health_response
  failed_when: health_response.status != 200
  changed_when: false
```

Với module `ansible.builtin.uri`, kết quả thường có các trường như `status`, `content`, `json`, `url` tùy phản hồi và tham số. Điều kiện thất bại phải dựa trên trường module thực sự trả về.

### 4.1. Những trường kết quả thường gặp

| Trường | Ý nghĩa thường gặp | Module ví dụ |
| --- | --- | --- |
| `rc` | Mã thoát của chương trình | `command`, `shell` |
| `stdout` | Nội dung đầu ra chuẩn | `command`, `shell` |
| `stderr` | Nội dung đầu ra lỗi | `command`, `shell` |
| `stdout_lines` | stdout được tách thành danh sách dòng | `command`, `shell` |
| `failed` | Cờ trạng thái lỗi trong kết quả task/module khi có | Nhiều module |
| `changed` | Cờ cho biết task/module báo thay đổi | Nhiều module |
| `status` | Mã trạng thái HTTP | `uri` |
| `json` | Nội dung JSON đã parse khi đáp ứng điều kiện | `uri` |
| `stat.exists` | File có tồn tại hay không | `stat` |

Không giả định mọi module đều có `rc`, `stdout` hoặc `status`. Ví dụ `ansible.builtin.stat` trả dữ liệu trong dictionary `stat`; truy cập `result.rc` trên output của `stat` là sai.

Có thể quan sát kết quả trong lab bằng:

```yaml
- name: In ket qua kiem tra
  ansible.builtin.debug:
    var: health_response
```

Không dùng `debug` để in toàn bộ kết quả nếu có thể chứa token, cookie, nội dung cấu hình bí mật hoặc dữ liệu cá nhân. Khi cần xử lý dữ liệu nhạy cảm, giới hạn trường và dùng `no_log: true` ở task phù hợp.

### 4.2. Điều kiện phải tính đến trường có thể không tồn tại

Một trường có thể không xuất hiện khi module lỗi sớm, task bị skipped hoặc module trả kết quả khác dự kiến. Dùng `default` khi có giá trị thay thế được định nghĩa rõ:

```yaml
failed_when: result.rc | default(1) not in [0, 2]
```

Ở ví dụ này, nếu `rc` không có thì mặc định là 1 và task được coi là failed. Chọn fallback phù hợp với yêu cầu. Đừng mặc định mọi trường không có đều đồng nghĩa thành công.

Với một task có `when` khiến nó bị bỏ qua, biến register vẫn có thể tồn tại nhưng mang trạng thái skipped; đừng truy cập trường chỉ có khi module thực thi nếu không kiểm tra tình trạng đó.

## 5. Kết hợp failed_when và changed_when

Hai từ khóa này giải quyết hai câu hỏi khác nhau:

- **`failed_when`**: kết quả có phải là lỗi không?
- **`changed_when`**: task có làm thay đổi trạng thái cần được Ansible ghi nhận không?

Một task có thể thành công nhưng changed; cũng có thể thành công nhưng không changed. Một task được xác định failed không nên bị xem là một thao tác thành công chỉ vì `changed_when` có biểu thức phù hợp.

Ví dụ một công cụ chỉ đọc có mã thoát đặc biệt nhưng vẫn không thay đổi hệ thống:

```yaml
- name: Kiem tra trang thai migration
  ansible.builtin.command:
    argv:
      - /usr/local/bin/migration-status
      - --check
  register: migration_status
  failed_when: migration_status.rc not in [0, 3]
  changed_when: false
```

Ở đây giả sử `rc=3` có nghĩa "chưa có migration cần áp dụng" và là trạng thái được chấp nhận. Task thành công theo quy tắc đã định nghĩa nhưng luôn không changed.

Ví dụ một task thực hiện cập nhật và chỉ báo changed khi công cụ xác nhận:

```yaml
- name: Cap nhat index ung dung
  ansible.builtin.command:
    argv:
      - /usr/local/bin/rebuild-index
      - --report
  register: rebuild_result
  failed_when: rebuild_result.rc != 0
  changed_when: "'INDEX_UPDATED' in rebuild_result.stdout"
  notify: Restart search service
```

Chuỗi `INDEX_UPDATED` cần là tín hiệu đáng tin cậy do chương trình quy định. Nếu công cụ thành công nhưng không cập nhật index, task không changed và handler không được notify. Nếu công cụ trả mã thoát khác 0, task failed theo điều kiện.

**Lưu ý:** Không đặt `changed_when: false` cho một task thực sự cần kích hoạt handler khi thay đổi; điều đó có thể ngăn thông báo được gửi. Ngược lại, không đặt `changed_when: true` vô điều kiện chỉ để ép handler chạy.

## 6. failed_when và các cách xử lý lỗi khác

Ansible cung cấp nhiều cơ chế có vẻ giống nhau nhưng mục đích khác nhau. Chọn đúng cơ chế giúp lỗi được xử lý minh bạch.

| Cơ chế | Tác dụng | Điều gì xảy ra với task? |
| --- | --- | --- |
| `failed_when` | Định nghĩa tiêu chí task bị đánh dấu failed | Có thể chấp nhận một số kết quả khác 0 hoặc nhận diện lỗi từ nội dung output |
| `ignore_errors: true` | Bỏ qua một số lỗi task để tiếp tục | Task vẫn được ghi nhận failed, nhưng play tiếp tục theo cơ chế ignore |
| `block/rescue/always` | Xây luồng xử lý khi block gặp lỗi | Chạy nhánh rescue khi có failure phù hợp; always để cleanup |
| `until/retries/delay` | Thử lại task đến khi điều kiện đạt hoặc hết số lần | Lặp thực thi và đánh giá điều kiện `until` |
| `any_errors_fatal` | Dừng các host/play tiếp theo khi có lỗi theo phạm vi quy định | Điều phối dừng rộng hơn thay vì chỉ xử lý host lỗi |
| `failed: false` trong task result | Trạng thái do module trả về hoặc được điều chỉnh bởi logic task | Không thay thế thiết kế điều kiện lỗi một cách có chủ đích |

### 6.1. failed_when không giống ignore_errors

Ví dụ chấp nhận mã thoát 1:

```yaml
- name: Chap nhan trang thai chua co file
  ansible.builtin.command:
    argv: [/usr/bin/test, -f, /tmp/app.ready]
  register: file_state
  failed_when: file_state.rc not in [0, 1]
  changed_when: false
```

Task sẽ không được đánh dấu failed với `rc=1`, vì đó là trạng thái được định nghĩa là bình thường cho bài kiểm tra.

Còn:

```yaml
- name: Thu kiem tra va bo qua loi neu co
  ansible.builtin.command:
    argv: [/usr/local/bin/app-check]
  ignore_errors: true
```

Nếu chương trình thất bại, Ansible vẫn ghi nhận task thất bại trong kết quả nhưng tiếp tục thực hiện những task sau trong các điều kiện mà `ignore_errors` áp dụng. Nó không làm lỗi trở thành một trạng thái nghiệp vụ được định nghĩa rõ ràng.

Dùng `failed_when` khi bạn biết **mã/kết quả nào được chấp nhận**. Dùng `ignore_errors` chỉ khi đã có lý do tiếp tục sau một lỗi và các bước sau được thiết kế để xử lý trạng thái đó.

### 6.2. failed_when và block/rescue

`rescue` xử lý một block khi một task trong block bị failed:

```yaml
- name: Kiem tra va cap nhat ung dung
  block:
    - name: Chay validation
      ansible.builtin.command:
        argv: [/usr/local/bin/app-validate]
      register: validation_result
      failed_when: validation_result.rc != 0

    - name: Ap dung cau hinh
      ansible.builtin.command:
        argv: [/usr/local/bin/app-apply]

  rescue:
    - name: Ghi nhan va xu ly loi validation/deploy
      ansible.builtin.debug:
        msg: "Khoi thao tac that bai, can kiem tra log va trang thai"

  always:
    - name: Bao cao ket thuc khoi
      ansible.builtin.debug:
        msg: "Da ket thuc khoi kiem tra"
```

Nếu `failed_when` đánh dấu task validation failed, Ansible chuyển sang `rescue` theo quy tắc block. Nếu bạn vô tình làm điều kiện quá rộng và task không failed như dự kiến, rescue sẽ không chạy. Ngược lại, nếu điều kiện quá chặt, rescue có thể được kích hoạt cho trạng thái được chấp nhận.

Khi rescue xử lý thành công, Ansible có thể xem block đã được phục hồi và tiếp tục; nếu cần giữ tín hiệu triển khai thất bại để pipeline dừng, hãy chủ động kết thúc bằng task fail hoặc cơ chế báo lỗi có chủ đích sau bước khôi phục. Không coi việc rescue chạy xong đồng nghĩa thay đổi ban đầu đã rollback.

## 7. Dùng failed_when với retries và until

Khi phải đợi dịch vụ sẵn sàng, bạn thường dùng `until`, `retries` và `delay`. Điều kiện `until` xác định khi nào dừng thử lại; `failed_when` xác định kết quả task có bị phân loại là lỗi hay không.

Ví dụ dùng `uri` để chờ endpoint:

```yaml
- name: Cho endpoint health san sang
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code: [200, 503]
  register: health_check
  until: health_check.status == 200
  retries: 10
  delay: 3
  failed_when: health_check.status not in [200, 503]
  changed_when: false
```

Trong ví dụ:

- Module chấp nhận HTTP status 200 và 503 qua `status_code`, để 503 không bị module tự đánh dấu failure trước khi điều kiện task xử lý.
- `until` tiếp tục thử cho đến khi status là 200 hoặc hết số lần thử.
- `failed_when` đánh dấu lỗi nếu status nằm ngoài tập được chấp nhận, ví dụ 404 hoặc 500.
- `changed_when: false` thể hiện đây là thao tác kiểm tra.

Đây là một chính sách ví dụ. Hãy chọn mã HTTP có ý nghĩa phù hợp với ứng dụng. Nếu 503 là trạng thái tạm thời cần chờ, nó được cho phép trong lần thử; nếu 503 phải là lỗi ngay, hãy điều chỉnh điều kiện và cách module xử lý.

Không dùng `failed_when: false` chỉ để `until` được tiếp tục thử. Hãy thiết kế rõ các trạng thái chấp nhận, trạng thái cần retry và trạng thái lỗi cuối cùng. Cũng cần kiểm tra rằng task được thực thi đủ số lần như mong muốn ở phiên bản Ansible đang dùng.

## 8. Tình huống thực tế: chương trình trả mã thoát có ý nghĩa riêng

Giả sử một lệnh nội bộ `deployment-check` có hợp đồng:

| Exit code | Nghĩa |
| ---: | --- |
| 0 | Cấu hình đã khớp |
| 2 | Có drift, cần chạy bước sửa |
| 10 trở lên | Lỗi tham số, quyền hoặc môi trường |

Bạn muốn task kiểm tra chấp nhận 0 và 2, sau đó chỉ chạy task sửa khi có drift.

```yaml
- name: Kiem tra drift
  ansible.builtin.command:
    argv:
      - /usr/local/bin/deployment-check
  register: drift_check
  failed_when: drift_check.rc not in [0, 2]
  changed_when: false

- name: Ap dung sua chua neu co drift
  ansible.builtin.command:
    argv:
      - /usr/local/bin/deployment-fix
  when: drift_check.rc == 2
  register: drift_fix
  changed_when: drift_fix.rc == 0
  failed_when: drift_fix.rc != 0
```

Đây là ví dụ minh họa hợp đồng exit code của một công cụ riêng; không chạy được nếu công cụ đó không tồn tại. Khi áp dụng, cần xác minh:

1. Chương trình có thật sự quy định `rc=2` là drift không?
2. Lệnh kiểm tra có chỉ đọc không? Nếu có, `changed_when: false` phù hợp.
3. Lệnh sửa có idempotent không? Nếu không, nên dùng module quản lý trạng thái thay vì command.
4. Nếu lệnh sửa thành công nhưng không thay đổi gì, điều kiện `changed_when` có phản ánh đúng output không?
5. Nếu task sửa lỗi, handler cần chạy có được notify dựa trên trạng thái changed chính xác không?

Trong playbook hạ tầng, ưu tiên module idempotent như `template`, `copy`, `package`, `user`, `service` nếu module đáp ứng yêu cầu. `failed_when` giúp đánh giá lỗi; nó không thay thế cơ chế quản lý trạng thái mong muốn.

## 9. Lỗi thường gặp khi viết failed_when

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Task không failed dù rc khác 0 | Điều kiện dùng list nên các mệnh đề được nối AND | Viết một biểu thức với `or` nếu chỉ một dấu hiệu đủ gây lỗi |
| Task failed dù trạng thái được chấp nhận | Điều kiện không liệt kê đúng mã thoát được phép | So sánh hợp đồng exit code, dùng `not in [..]` |
| `'dict object' has no attribute 'rc'` | Module không trả trường rc hoặc register không như dự kiến | Xem output module, dùng đúng field như `stat.exists` hoặc `uri.status` |
| Lỗi biến undefined trong failed_when | Task bị skipped hoặc trường chưa được tạo | Rà `when`, register và dùng fallback có chủ đích |
| Stderr chứa WARNING làm task fail | Coi mọi stderr là lỗi | Phân biệt cảnh báo và lỗi nghiêm trọng bằng chuỗi/mã cụ thể |
| Lệnh trả rc=0 nhưng nghiệp vụ sai | Chương trình biểu diễn lỗi trong stdout/JSON hoặc trạng thái ứng dụng | Kiểm tra nội dung/field nghiệp vụ và viết thêm điều kiện |
| Rescue không chạy | Task không bị đánh dấu failed do failed_when quá rộng hoặc bị ignore | Kiểm tra trạng thái task và điều kiện thực tế |
| Handler không được notify | `changed_when: false` hoặc task không changed | Sửa điều kiện changed cho đúng; không ép changed tùy tiện |
| Retry dừng sai lúc | Nhầm failed_when với until | Xác định riêng trạng thái cần retry, điều kiện thành công và điều kiện lỗi |
| Pipeline vẫn tiếp tục sau rescue | Rescue xử lý thành công làm block được xem là recovered | Nếu phải báo thất bại cuối, chủ động fail sau bước phục hồi có kiểm soát |

### 9.1. Quy trình điều tra

```text
Xác định module và hợp đồng output
            |
            v
Đọc result: rc / stdout / stderr / status / fields
            |
            v
Viết bảng trạng thái chấp nhận và trạng thái lỗi
            |
            v
Chuyển yêu cầu thành biểu thức AND/OR rõ ràng
            |
            v
Kiểm tra kết quả failed/success trên dữ liệu mẫu
            |
            v
Rà changed_when, notify, rescue và until
            |
            v
Thử trên localhost hoặc một managed host giới hạn
```

Khi lỗi phát sinh, không chỉ nhìn dòng `fatal` cuối cùng. Hãy xem **module result** và đối chiếu với logic `failed_when`; có thể module đã trả output đúng nhưng điều kiện phân loại bị viết sai.

## 10. Bài lab: phân loại mã thoát mà không làm thay đổi hệ thống

Bài lab sử dụng `localhost` với module `ansible.builtin.command` và lệnh `/usr/bin/test` trên hệ Linux. Lệnh chỉ kiểm tra file, không tạo hoặc sửa file.

### 10.1. Inventory

```ini
[lab]
localhost ansible_connection=local
```

### 10.2. Playbook failed-when.yml

```yaml
---
- name: Minh hoa failed_when voi ma thoat
  hosts: lab
  gather_facts: false

  tasks:
    - name: Kiem tra file lab co ton tai
      ansible.builtin.command:
        argv:
          - /usr/bin/test
          - -f
          - /tmp/ansible-failed-when-demo
      register: file_check
      failed_when: file_check.rc not in [0, 1]
      changed_when: false

    - name: Bao cao ket qua
      ansible.builtin.debug:
        msg: >-
          {{ 'File ton tai' if file_check.rc == 0
             else 'File chua ton tai' }}

    - name: Kiem tra dieu kien bat buoc cua bai lab
      ansible.builtin.assert:
        that:
          - file_check.rc in [0, 1]
        fail_msg: "Ma thoat nam ngoai tap chap nhan"
```

Ở Linux, `test -f` trả 0 nếu file tồn tại và 1 nếu không. Task đầu chấp nhận hai kết quả; các mã khác được phân loại failure. `assert` xác nhận mã thoát nằm trong tập mong đợi.

Chạy:

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini failed-when.yml --syntax-check
ansible-playbook -i inventory.ini failed-when.yml
```

Không phụ thuộc file đã tồn tại hay chưa; cả hai trường hợp đều là trạng thái được chấp nhận. Bài lab không cần sudo và không làm thay đổi file.

### 10.3. Thử sai điều kiện để thấy failure

Trong bản sao lab, đổi dòng:

```yaml
failed_when: file_check.rc not in [0, 1]
```

thành:

```yaml
failed_when: file_check.rc == 1
```

Nếu file không tồn tại, task sẽ failed. Nếu file có tồn tại, task không failed từ điều kiện đó. Đây là phép thử để quan sát cách một biểu thức quyết định trạng thái task; hãy hoàn nguyên điều kiện sau khi thử.

### 10.4. Quan sát khác biệt giữa AND và OR

Giả sử kết quả là:

```yaml
rc: 2
stderr: "permission denied"
```

Điều kiện dạng list:

```yaml
failed_when:
  - result.rc != 0
  - "'FATAL' in result.stderr"
```

Kết quả: điều kiện đầu đúng, điều kiện thứ hai sai, nên toàn bộ list AND là **false**; task không failed theo điều kiện này.

Điều kiện dạng OR:

```yaml
failed_when: result.rc != 0 or 'FATAL' in result.stderr
```

Kết quả: điều kiện đầu đúng nên tổng OR là **true**; task failed.

Trong môi trường thực tế, nếu `permission denied` phải được nhận diện là lỗi, biểu thức nên kiểm tra đúng chuỗi đó hoặc mã thoát; ví dụ này chỉ minh họa khác biệt logic.

## 11. Checklist khi review failed_when

- [ ] Đã xác định đúng các trường mà module thực sự trả về (`rc`, `stdout`, `stderr`, `status`, dictionary kết quả).
- [ ] Đã đọc tài liệu của chương trình để hiểu mã thoát và output; không tự đặt quy ước.
- [ ] Đã liệt kê rõ trạng thái nào được chấp nhận và trạng thái nào phải fail.
- [ ] Biểu thức `failed_when` dùng đúng AND/OR; nhớ list điều kiện được nối bằng AND.
- [ ] Không truy cập trường có thể undefined mà thiếu kiểm tra/fallback phù hợp.
- [ ] `changed_when` độc lập với `failed_when` và phản ánh đúng trạng thái thay đổi.
- [ ] Đã kiểm tra ảnh hưởng tới handler `notify`, `block/rescue/always`, `ignore_errors` và `until/retries`.
- [ ] Không dùng `ignore_errors` để thay thế việc định nghĩa trạng thái được chấp nhận.
- [ ] Không dùng `failed_when: false` chỉ để làm pipeline xanh hoặc che lỗi chưa phân tích.
- [ ] Output có secret đã được bảo vệ bằng `no_log` và không bị in qua debug.
- [ ] Đã chạy `--syntax-check` và kiểm thử các nhánh kết quả trên lab hoặc host giới hạn.
- [ ] Sau khi chạy thật, đã kiểm tra trạng thái nghiệp vụ và tài nguyên trên managed node, không chỉ dựa vào task báo ok.

**Ghi nhớ:** `failed_when` là nơi bạn chuyển hợp đồng kết quả của module/chương trình thành quy tắc thành công–thất bại của Ansible. Điều kiện đúng cần thể hiện rõ mã thoát, nội dung phản hồi và logic AND/OR; đồng thời phải nhất quán với `changed_when`, handler và luồng xử lý lỗi. Khi kiểm tra trên lab và xác nhận theo từng host, playbook sẽ báo lỗi chính xác hơn và giúp vận hành hạ tầng có kiểm soát.

