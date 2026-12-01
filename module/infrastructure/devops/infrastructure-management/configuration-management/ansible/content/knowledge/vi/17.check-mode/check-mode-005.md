# Xử lý task phụ thuộc vào kết quả chưa được tạo trong check mode

Khi chạy playbook với `--check`, Ansible mô phỏng những thay đổi mà task có thể thực hiện thay vì áp dụng chúng lên host đích. Chế độ này hữu ích khi review cập nhật package, render cấu hình hoặc triển khai nhiều máy. Tuy nhiên, **check mode không mô phỏng đầy đủ mọi luồng dữ liệu của playbook**.

Một lỗi thường gặp xuất hiện khi task sau phụ thuộc vào kết quả task trước qua `register`. Task đầu có thể tạo file, chạy lệnh, truy vấn API hoặc cài một công cụ; task sau đọc `stdout`, `stat` hay một trường response. Trong check mode, task đầu có thể bị bỏ qua hoặc chỉ trả dự đoán, nên dữ liệu runtime mà task sau cần chưa được tạo.

Bài học thuộc chương **Chế độ kiểm tra** của module tự động hóa cấu hình hạ tầng bằng Ansible. Nội dung tập trung vào cách nhận diện dependency, phân biệt output mô phỏng với output thật, sử dụng `ansible_check_mode` và thuộc tính `check_mode` theo task, tách probe chỉ đọc khỏi thao tác có tác dụng phụ và thiết kế dry run trung thực, có thể kiểm chứng.

## 1. Check mode mô phỏng điều gì?

Chạy một playbook ở check mode:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --check
```

Ansible đặt lượt chạy vào chế độ kiểm tra. Với module hỗ trợ check mode, module cố gắng đọc trạng thái hiện tại và dự đoán thay đổi cần thực hiện, nhưng không áp dụng thay đổi lên host. Ví dụ `template` có thể so sánh nội dung render với file hiện tại và báo `changed` nếu nội dung sẽ khác.

| Nhóm task | Hành vi thường gặp trong check mode |
| --- | --- |
| Module có hỗ trợ check mode | Có thể dự đoán thay đổi mà không áp dụng |
| Module không hỗ trợ check mode | Thường không thực hiện và không tạo kết quả mô phỏng tương đương |
| Task có `check_mode: false` | Chạy theo chế độ bình thường, có thể thay đổi host dù playbook có `--check` |
| Task có `check_mode: true` | Bị ép chạy ở chế độ mô phỏng ngay cả khi playbook chạy bình thường |

Check mode là **khả năng theo từng module**, không phải sandbox bảo đảm mọi hành động đều vô hại. Module hỗ trợ check mode có thể cung cấp dự đoán đầy đủ hoặc một phần; module không hỗ trợ không tự nhiên có kết quả dự đoán chỉ vì toàn playbook được gọi với `--check`.

### Ví dụ mô phỏng cấu hình

```yaml
- name: Xem trước file cấu hình ứng dụng
  ansible.builtin.template:
    src: catalog.yml.j2
    dest: /etc/catalog/catalog.yml
    owner: root
    group: root
    mode: '0640'
```

Khi chạy check mode, module có thể báo file cần thay đổi mà không ghi nội dung mới lên host. Đây là tình huống phù hợp để kết hợp `--check` và `--diff`; vẫn cần biết module có hỗ trợ cả hai chế độ và tránh hiển thị dữ liệu bí mật.

## 2. Vì sao task phụ thuộc kết quả có thể bị lỗi?

Xét một playbook tạo metadata phát hành rồi dùng kết quả:

```yaml
- name: Tạo metadata phát hành
  ansible.builtin.command:
    cmd: /usr/local/bin/catalog-release prepare
  register: release_prepare

- name: In mã phát hành
  ansible.builtin.debug:
    msg: "Release: {{ release_prepare.stdout }}"
```

Trong chạy bình thường, lệnh có thể thực thi, tạo metadata và trả mã phát hành qua stdout. Trong check mode, `command` không tự hiểu lệnh có thể thay đổi hệ thống và thường không chạy lệnh theo cách tạo output runtime. Task sau vì thế có thể thiếu `stdout` hoặc nhận kết quả không hữu ích.

Đây không phải lỗi YAML. Playbook có thể parse thành công, nhưng **dependency runtime bị đứt trong mô phỏng**.

Dấu hiệu thường gặp:
- Task trước bị `skipped` hoặc không cung cấp trường kết quả cần thiết.
- Task sau lỗi undefined variable hoặc missing key.
- Điều kiện `when` đọc biến register nhưng không có trường mong đợi.
- Playbook chạy thật thành công nhưng check mode dừng giữa chừng ở task phụ thuộc.

Không nên vội thêm `ignore_errors` để che lỗi. Hãy xác định task tạo dữ liệu, khả năng check mode của module và trường chính xác task sau cần dùng.

## 3. Hiểu biến `register` trong check mode

`register` lưu kết quả task thành biến trên host hiện tại. Cấu trúc biến phụ thuộc module; thường có các trường như `rc`, `stdout`, `stderr`, `changed`, `failed`, `skipped` hoặc dữ liệu riêng của module.

Ví dụ một probe đọc phiên bản:

```yaml
- name: Đọc phiên bản catalog
  ansible.builtin.command: /usr/local/bin/catalog --version
  register: catalog_version
  changed_when: false

- name: Hiển thị phiên bản
  ansible.builtin.debug:
    msg: "Catalog version: {{ catalog_version.stdout }}"
```

Nếu lệnh `--version` chỉ đọc và được phép chạy trong check mode, kết quả register có thể cung cấp stdout. Nhưng nếu task bị skip, không nên giả định biến register có đầy đủ các trường giống kết quả chạy thành công. Biến có thể vẫn được tạo với trạng thái skipped; điều đó không có nghĩa `stdout` tồn tại.

Có thể bảo vệ task tiêu thụ dữ liệu:

```yaml
- name: In phiên bản khi probe có output
  ansible.builtin.debug:
    msg: "{{ catalog_version.stdout }}"
  when:
    - catalog_version is defined
    - catalog_version is not skipped
    - catalog_version.stdout is defined
```

Các điều kiện này ngăn truy cập trường không tồn tại. Chúng **không tạo dữ liệu còn thiếu**; nếu probe bị skip, task debug cũng sẽ skip.

Không suy luận task đã chạy chỉ vì biến register tồn tại. Hãy kiểm tra trạng thái kết quả và đúng trường mà bạn chuẩn bị sử dụng.

## 4. Lập bản đồ dependency trước khi xử lý

| Task tạo dữ liệu | Task sau cần | Rủi ro trong check mode |
| --- | --- | --- |
| `command` tạo artifact | `stdout` chứa đường dẫn/ID | Lệnh bị skip, ID không được tạo |
| `stat` kiểm tra file | `stat.exists` | File dự kiến được tạo ở task trước chưa có thật |
| `package` cài runtime | Lệnh kiểm tra version | Binary chưa được cài thật trong mô phỏng |
| `uri` POST tạo resource | ID trong response | POST có side effect, không nên ép chạy chỉ để có ID |
| `template` render file | Handler hoặc task kiểm tra file | File mới có thể chỉ là trạng thái dự đoán |
| `setup` hoặc `package_facts` | Facts/package state | Thường phù hợp hơn nếu chỉ đọc và môi trường đáp ứng |

Với từng cặp task, hãy trả lời:
1. Task trước chỉ đọc hay có tác dụng phụ?
2. Module có hỗ trợ check mode không?
3. Task sau cần trường dữ liệu nào?
4. Có thể lấy trường đó từ probe chỉ đọc không?
5. Trong dry run, nên bỏ qua nhánh phụ thuộc hay tách bước kiểm tra riêng?
6. Dữ liệu mock có thể dùng cho kiểm thử logic mà không giả vờ resource thật đã tồn tại không?

Cách lập bản đồ này giúp xử lý dependency ở đúng chỗ, thay vì thêm các điều kiện hoặc ignore rải rác.

## 5. Dùng `ansible_check_mode` để chọn nhánh phù hợp

`ansible_check_mode` là magic variable boolean của Ansible:
- `true` khi playbook đang chạy check mode.
- `false` khi chạy bình thường.

Nếu task có thể tạo tài nguyên thật, ví dụ POST API, hãy bỏ qua trong check mode:

```yaml
- name: Tạo node trong inventory service
  ansible.builtin.uri:
    url: https://inventory-api.example.net/v1/nodes
    method: POST
    body_format: json
    body:
      hostname: "{{ inventory_hostname }}"
    status_code:
      - 200
      - 201
  register: node_create
  when: not ansible_check_mode
```

Trong check mode task bị skip, tránh tạo side effect. Task dùng response ID phải được giới hạn cùng nhánh:

```yaml
- name: In ID node sau khi tạo
  ansible.builtin.debug:
    msg: "Node ID: {{ node_create.json.id }}"
  when:
    - not ansible_check_mode
    - node_create is defined
    - node_create.json is defined
    - node_create.json.id is defined
```

Task POST ở ví dụ đầu đăng ký `node_create`. Trong check mode, task ID cũng skip. Đây là kết quả trung thực: dry run đã xác minh dữ liệu đầu vào, nhưng chưa tạo node.

Nếu cần kiểm tra API trong check mode, dùng một probe GET độc lập:

```yaml
- name: Kiểm tra API health trong check mode
  ansible.builtin.uri:
    url: https://inventory-api.example.net/health
    method: GET
    status_code: 200
  when: ansible_check_mode
```

Probe health không thay thế response ID của POST và không chứng minh node đã được tạo.

## 6. Thuộc tính `check_mode` ở cấp task

`check_mode` có thể ghi đè chế độ chung cho một task:

| Khai báo | Hành vi |
| --- | --- |
| Không khai báo | Task theo chế độ chung và khả năng module hỗ trợ |
| `check_mode: true` | Ép task chạy mô phỏng dù playbook chạy bình thường |
| `check_mode: false` | Ép task chạy bình thường dù playbook có `--check` |

### 6.1. Ép task chạy mô phỏng

Có thể dùng để dự đoán thay đổi của một task ngay cả trong lượt chạy bình thường:

```yaml
- name: Dự đoán cấu hình sẽ thay đổi
  ansible.builtin.template:
    src: catalog.yml.j2
    dest: /etc/catalog/catalog.yml
  check_mode: true
  register: config_prediction

- name: Báo kết quả dự đoán
  ansible.builtin.debug:
    msg: "File cấu hình sẽ thay đổi."
  when: config_prediction.changed | default(false)
```

Module phải hỗ trợ check mode để dự đoán có ý nghĩa. `config_prediction.changed` là trạng thái dự kiến, không phải bằng chứng file thật đã được ghi.

### 6.2. Ép task chạy bình thường trong check mode

Đây là lựa chọn cần thận trọng:

```yaml
- name: Đọc phiên bản bằng lệnh chỉ đọc
  ansible.builtin.command: /usr/local/bin/catalog --version
  register: catalog_version
  changed_when: false
  check_mode: false
```

Ví dụ chỉ an toàn nếu lệnh `--version` thực sự chỉ đọc, không sửa file, không tạo lock và không kích hoạt service. Khi `check_mode: false` được đặt, task chạy theo chế độ bình thường và **có thể thay đổi hệ thống thật**, dù command là `ansible-playbook --check`.

Không ép task thay đổi chạy chỉ vì task sau cần dữ liệu. Lệnh tạo artifact, POST API, cài package bằng shell hoặc restart service có thể tạo side effect trong khi người vận hành tưởng đang dry run.

Quy tắc:
- Probe chỉ đọc đã xác minh: có thể cân nhắc `check_mode: false`.
- Task có side effect: bỏ qua trong check mode hoặc thiết kế nhánh kiểm tra riêng.
- Module hỗ trợ check mode: để module dự đoán.
- Task sau phụ thuộc trạng thái chỉ xuất hiện sau thay đổi: tách dự đoán và xác minh sau triển khai.

## 7. Probe chỉ đọc nhưng vẫn cần prerequisite

Ví dụ probe version:

```yaml
- name: Kiểm tra phiên bản catalog đang cài
  hosts: appservers
  gather_facts: false
  tasks:
    - name: Đọc phiên bản
      ansible.builtin.command: /usr/local/bin/catalog --version
      register: installed_version
      changed_when: false
      check_mode: false

    - name: Hiển thị version nếu có
      ansible.builtin.debug:
        msg: "{{ installed_version.stdout }}"
      when:
        - installed_version is defined
        - installed_version.stdout is defined
        - installed_version.stdout | length > 0
```

Task probe chỉ đọc nên có thể chạy trong check mode. Nhưng nếu binary `catalog` chỉ được cài ở một task package đứng trước cùng play, package task có thể chỉ mô phỏng; binary chưa tồn tại thật và probe vẫn thất bại.

Giải pháp:
- Đọc trạng thái package bằng facts phù hợp nếu đó là điều cần biết.
- Skip probe runtime khi prerequisite chưa có.
- Tách cài đặt và xác minh thành các lượt/phase rõ ràng.
- Dùng fixture hoặc mock ở tầng kiểm thử để kiểm tra logic phụ thuộc, không cài prerequisite thật trong dry run.

`check_mode: false` không tạo ra prerequisite chưa tồn tại.

## 8. Phân biệt dữ liệu dự đoán và tài nguyên thật

Một task có hỗ trợ check mode có thể trả `changed: true` để báo module dự kiến sẽ thay đổi. Task sau có thể dùng giá trị này để thông báo kế hoạch:

```yaml
- name: Dự đoán nội dung file
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/catalog/app.conf
  check_mode: true
  register: template_preview

- name: Báo file sẽ thay đổi
  ansible.builtin.debug:
    msg: "Cấu hình dự kiến được cập nhật."
  when:
    - template_preview is defined
    - template_preview.changed | default(false)
```

Task debug chỉ báo dự đoán, không giả định file đã ghi. Cấu trúc trường kết quả cụ thể phụ thuộc module; hãy dùng trường mà module hỗ trợ và tài liệu mô tả.

Check mode có thể mô phỏng thay đổi file, nhưng không chứng minh ứng dụng đã reload hoặc health endpoint đã hoạt động. Những xác minh end-to-end cần lượt triển khai thật có kiểm soát.

## 9. Khi kết hợp `when`, handler và loop

### Điều kiện dựa trên register

```yaml
- name: Kiểm tra cấu hình catalog
  ansible.builtin.command: /usr/local/bin/catalog config-check
  register: config_check
  changed_when: false
  check_mode: false

- name: In stderr khi kiểm tra trả lỗi
  ansible.builtin.debug:
    msg: "{{ config_check.stderr }}"
  when:
    - config_check is defined
    - config_check.rc is defined
    - config_check.rc != 0
```

Ví dụ chỉ phù hợp nếu `config-check` chỉ đọc và prerequisite tồn tại. Nếu task đầu trả mã khác 0, nó sẽ fail theo mặc định và task sau không tự chạy; cần `block/rescue` hoặc chính sách lỗi rõ ràng nếu muốn ghi nhận kết quả thất bại.

### Handler không chứng minh service đã reload thật

Trong check mode, module có thể dự đoán template sẽ thay đổi và notification handler có thể được mô phỏng. Handler cũng chạy theo chế độ kiểm tra; module service không thực hiện reload thật. Vì vậy, handler trong dry run không chứng minh daemon đã nạp cấu hình.

Dùng `validate` của template để kiểm tra file ứng viên trước khi thay thế. Sau khi triển khai thật, kiểm tra service và endpoint để xác minh kết quả.

### Loop và register

Khi task có `loop` và `register`, kết quả thường nằm trong list `results`. Nếu item bị skip hoặc module không cung cấp output, không giả định mọi phần tử có cùng trường.

```yaml
- name: Đọc version các công cụ đã cài
  ansible.builtin.command: "{{ item }} --version"
  loop:
    - /usr/bin/git
    - /usr/bin/curl
  loop_control:
    label: "{{ item }}"
  register: tool_versions
  changed_when: false
  check_mode: false

- name: In version các lệnh thành công
  ansible.builtin.debug:
    msg: "{{ result.item }}: {{ result.stdout }}"
  loop: "{{ tool_versions.results }}"
  loop_control:
    loop_var: result
  when:
    - result.rc is defined
    - result.rc == 0
    - result.stdout is defined
```

Đây là lệnh đọc-only; các binary phải có sẵn. Nếu một lệnh không tồn tại, task command có thể fail. Đừng dùng `check_mode: false` cho lệnh cài đặt hoặc thay đổi.

## 10. Những cách xử lý nên tránh

| Cách làm | Vấn đề | Hướng tốt hơn |
| --- | --- | --- |
| Ép mọi task bằng `check_mode: false` | Dry run có thể thay đổi hệ thống thật | Chỉ ép chạy probe đã xác nhận read-only |
| Dùng `ignore_errors` để bỏ lỗi thiếu stdout | Che dependency bị đứt | Kiểm tra trạng thái register và thiết kế nhánh phù hợp |
| Gán ID giả rồi dùng như resource thật | Báo cáo sai rằng resource đã được tạo | Tách nhánh dự đoán và triển khai |
| Giả định `command` luôn chạy trong check mode | Task có thể bị skip | Kiểm tra hỗ trợ module và dùng probe có chủ đích |
| Dựa vào `changed` mô phỏng để tuyên bố service khỏe | Không có thay đổi thật | Canary và health check sau triển khai |
| Ép cài prerequisite trong dry run | Tạo side effect ngoài ý định | Chuẩn bị ở phase triển khai riêng |
| Chỉ kiểm tra register is defined | Biến có thể là kết quả skipped, thiếu trường | Kiểm tra trạng thái và trường cụ thể |
| Dùng diff rộng trên dữ liệu bí mật | Có thể lộ secret | Giới hạn host, đặt `diff: false` ở task nhạy cảm |

## 11. Quy trình thiết kế playbook có dependency

1. **Liệt kê dependency:** task nào tạo dữ liệu, task sau cần trường gì?
2. **Kiểm tra hỗ trợ check mode:** xác minh hành vi module theo tài liệu.
3. **Tách probe read-only:** dùng `setup`, `package_facts`, `stat`, command chỉ đọc hoặc GET API khi thích hợp.
4. **Bảo vệ task tiêu thụ:** kiểm tra register tồn tại, trạng thái skipped và trường cần dùng.
5. **Tạo nhánh dry-run rõ ràng:** `ansible_check_mode` để bỏ qua task có side effect và thông báo giới hạn.
6. **Chỉ ép chạy bình thường khi an toàn:** `check_mode: false` chỉ cho probe đã xác minh read-only.
7. **Validate đầu ra:** dùng check mode và validate module khi có.
8. **Chạy canary thật:** sau khi review, triển khai lên một host/nhóm nhỏ và kiểm tra dịch vụ.
9. **Mở rộng có điều kiện:** chỉ tiếp tục khi health check và quan sát hệ thống đạt yêu cầu.

Ví dụ preflight:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit app01 --check --diff
```

Lượt check mô phỏng và lượt chạy thật có tác động khác nhau. `--check` không thay thế kiểm thử staging; `--diff` có thể lộ mật khẩu, token hoặc nội dung cấu hình nhạy cảm.

## 12. Bài thực hành và câu hỏi tự kiểm tra

### Bài thực hành 1: tạo dependency bị thiếu trong check mode

Tạo playbook lab gồm:
1. Một task `command` tạo file metadata trong thư mục tạm và đăng ký output.
2. Một task sau đọc output, in đường dẫn file.

Chạy bình thường, sau đó chạy `--check` để quan sát task đầu có thể không tạo kết quả runtime. Ghi nhận task sau bị ảnh hưởng thế nào. Chỉ thao tác trong thư mục lab.

### Bài thực hành 2: thay bằng probe read-only

Thay task tạo file bằng lệnh đọc trạng thái, ví dụ `/usr/bin/git --version`. Đặt `changed_when: false` và `check_mode: false` sau khi xác minh lệnh chỉ đọc. Chạy check mode rồi xác nhận register có stdout.

### Bài thực hành 3: phân biệt dự đoán và triển khai

1. Dùng `template` với `register` và `check_mode: true`.
2. Dùng `debug` đọc `result.changed` để báo file sẽ thay đổi.
3. Chạy playbook bình thường và check mode để so sánh.
4. Xác minh task chỉ báo dự đoán không ghi file trong chế độ mô phỏng.
5. Chạy thật trên host lab và kiểm tra file/service.
6. Ghi lại module nào hỗ trợ check mode và task nào cần probe riêng.

### Câu hỏi tự kiểm tra

**1. Vì sao task sau có thể lỗi khi playbook chạy với `--check`?**  
Task trước có thể không thực thi hoặc không tạo kết quả runtime; biến register thiếu trường mà task sau cần.

**2. `register` có chắc chắn không tồn tại khi task bị skip không?**  
Không. Biến có thể tồn tại với trạng thái skipped nhưng thiếu các trường output bình thường.

**3. `ansible_check_mode` dùng để làm gì?**  
Nhận biết lượt chạy đang ở check mode và chọn nhánh phù hợp, chẳng hạn bỏ qua POST API có side effect.

**4. `check_mode: false` có an toàn khi dùng cùng `--check` không?**  
Chỉ khi task được cố ý chạy bình thường và tác dụng phụ đã được đánh giá. Nó có thể sửa hệ thống thật trong dry run.

**5. `check_mode: true` có nghĩa task thực hiện thay đổi ngay không?**  
Không. Nó ép task chạy mô phỏng; module cần hỗ trợ check mode để dự đoán có ý nghĩa.

**6. `ignore_errors` có giải quyết việc thiếu stdout không?**  
Không. Nó chỉ thay đổi cách xử lý lỗi và có thể che vấn đề dữ liệu chưa được tạo.

**7. Check mode có xác nhận ứng dụng khỏe sau reload không?**  
Không. Nó không áp dụng thay đổi thật; cần triển khai canary và health check sau đó.

**8. Khi nào nên tách play thay vì thêm nhiều điều kiện check mode?**  
Khi task tạo prerequisite cần chạy thật trước bước xác minh, hoặc khi bước chuẩn bị và kiểm tra có vòng đời, quyền và tác động khác nhau.

Check mode hữu ích khi playbook được thiết kế có ý thức về **khả năng mô phỏng và dependency dữ liệu**. Hãy phân biệt dự đoán với output runtime, bảo vệ task tiêu thụ bằng kiểm tra trạng thái register, chỉ ép chạy bình thường với probe read-only đã xác minh và thông báo rõ những phần không thể mô phỏng. Dry run khi đó cung cấp thông tin đáng tin để review thay đổi mà không tạo side effect bất ngờ trên host.

## Tài liệu tham khảo chính thức

- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbooks_checkmode.html)
- [Ansible — Conditionals, including registered variables](https://docs.ansible.com/projects/ansible/latest/playbooks_conditionals.html)
- [Ansible — ansible.builtin.command module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html)
- [Ansible — ansible.builtin.template module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — Playbook keywords: check_mode](https://docs.ansible.com/projects/ansible-core/devel/reference_appendices/playbooks_keywords.html)
