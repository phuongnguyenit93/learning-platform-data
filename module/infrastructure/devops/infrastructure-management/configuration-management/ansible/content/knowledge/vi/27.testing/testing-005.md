# Chạy lại playbook để kiểm chứng tính lặp lại không đổi

Một playbook Ansible có thể chạy thành công lần đầu nhưng vẫn gây gián đoạn khi được chạy lại. Ví dụ, nếu tác vụ khởi động lại dịch vụ ở mọi lượt thực thi, hệ thống có thể mất kết nối ngắn dù file cấu hình không thay đổi. Nếu một lệnh thêm cùng một dòng vào file mỗi lần chạy, nội dung sẽ ngày càng sai lệch. Do đó, **“playbook chạy thành công” chưa đủ để kết luận quá trình tự động hóa cấu hình đáng tin cậy**.

Trong chương **Kiểm thử** của module quản lý cấu hình hạ tầng bằng Ansible, bài này hướng dẫn **chạy lại cùng playbook trên cùng trạng thái mong muốn để kiểm chứng tính lặp lại không đổi (idempotence)**. Kỹ thuật này đặc biệt quan trọng khi quản lý inventory, kết nối nhiều máy, playbook, module, role, biến Jinja2, collections và Ansible Vault. Một playbook có tính lặp lại tốt cho phép đội vận hành sử dụng chung cùng logic cho các lần triển khai, rà soát drift và sửa lỗi mà hạn chế thay đổi không cần thiết.

Kết thúc bài, bạn sẽ có thể chạy một thử nghiệm hai lượt, đọc `PLAY RECAP`, giải thích chỉ số `changed`, tìm tác vụ gây thay đổi lặp lại, chỉnh `command`/`shell` hoặc template để tránh thay đổi giả, và đưa kiểm chứng idempotence vào quy trình triển khai an toàn.

## 1. Idempotence nghĩa là gì trong Ansible?

Trong quản lý cấu hình, **idempotence** diễn tả tính chất: khi trạng thái đích đã đạt yêu cầu, áp dụng lại cùng thao tác với cùng đầu vào sẽ không cần tạo thêm thay đổi lên trạng thái đó.

Nếu ký hiệu `F(S, C)` là phép áp dụng cấu hình mong muốn `C` lên trạng thái hệ thống `S` thì trực giác của tính idempotent là:

\[
F(F(S,C),C) = F(S,C)
\]

Ý nghĩa thực tế:

- **Lượt chạy đầu tiên:** Ansible có thể phải tạo thư mục, đặt file, cài package và bật service để đạt trạng thái mong muốn.
- **Lượt chạy thứ hai:** nếu không có ai sửa máy hoặc đổi biến, role/collection, package, template và nguồn dữ liệu, các tác vụ khai báo trạng thái thường báo **`ok`** thay vì **`changed`**.
- **Lượt chạy sau khi có drift:** nếu ai đó sửa file trái với khai báo, Ansible có thể cần báo **`changed`** và phục hồi file. Điều đó **không tự động có nghĩa playbook không idempotent**: đầu vào về trạng thái thực tế đã thay đổi.

Trong Ansible, kết quả `changed: true` là **tín hiệu do module hoặc logic tác vụ báo cáo**. Nó có ích nhưng không phải bằng chứng tuyệt đối rằng tất cả thay đổi đều có tác dụng thực tế. Ví dụ, một task `shell` có thể mặc định báo `changed` dù chỉ đọc dữ liệu. Ngược lại, khai báo `changed_when: false` có thể khiến tác vụ ghi file không được ghi nhận là thay đổi.

### Idempotence khác với những thuộc tính nào?

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Thành công (success)** | Task có chạy xong không? | `failed=0` trong recap |
| **Đúng trạng thái (correctness)** | File và service có đúng yêu cầu không? | Nội dung file khớp template và dịch vụ hoạt động |
| **Lặp lại không đổi (idempotence)** | Chạy lại khi đầu vào và trạng thái không đổi có tạo thay đổi thừa không? | Lượt hai `changed=0` |
| **Hội tụ (convergence)** | Sau khi phát hiện drift, tác vụ có đưa hệ thống về đích không? | File bị sửa tay được khôi phục |
| **An toàn vận hành** | Thay đổi có gây gián đoạn hoặc lộ bí mật không? | Restart chỉ khi cần, không in token ra log |

Một playbook có `failed=0` nhưng `changed=5` ở mọi lần chạy cần được điều tra. Ngược lại, playbook luôn báo `changed=0` vì cố tình đặt `changed_when: false` cũng chưa chứng minh trạng thái đích là đúng.

## 2. Quy trình thử nghiệm chuẩn: chạy hai lượt trên cùng trạng thái

Để kiểm chứng tính lặp lại không đổi, cần giữ **cùng playbook, cùng inventory, cùng host, cùng biến, cùng phiên bản role/collection và cùng dữ liệu ngoài** trong hai lượt liên tiếp.

```mermaid
flowchart TD
    A["Chuẩn bị host thử nghiệm và đầu vào cố định"] --> B["Chạy playbook lượt 1"]
    B --> C{"Lượt 1 thành công?"}
    C -- "Không" --> X["Sửa lỗi và chạy lại quy trình"]
    C -- "Có" --> D["Kiểm tra trạng thái mong muốn"]
    D --> E["Chạy lại cùng playbook lượt 2"]
    E --> F{"failed=0 và changed=0?"}
    F -- "Có" --> G["Đạt tín hiệu idempotence"]
    F -- "Không" --> H["Tìm task thay đổi hoặc thất bại"]
    H --> I["Sửa nguyên nhân và thử lại"]
    I --> B
```

Quy trình cụ thể:

1. **Kiểm tra host đích:** xác nhận inventory và phạm vi bằng `--list-hosts`; chỉ dùng host có quyền thử nghiệm.
2. **Kiểm tra cú pháp:** chạy `--syntax-check`, kiểm tra biến và dependency đã được cung cấp.
3. **Chạy thật lượt một:** đưa hệ thống về trạng thái mong muốn và xác nhận tác vụ không thất bại.
4. **Xác minh trạng thái:** đọc file, trạng thái service hoặc health endpoint; không chỉ nhìn chỉ số `changed`.
5. **Chạy thật lượt hai:** dùng **đúng bộ đầu vào của lượt một**, không cố ý thay đổi host giữa hai lần.
6. **Đọc recap và tác vụ chi tiết:** kỳ vọng `failed=0` và `changed=0` ở lượt hai trong bài thử ổn định.
7. **Điều tra nếu còn thay đổi:** tìm chính xác task báo `changed`, kiểm tra dữ liệu biến động và cách module quyết định trạng thái.

**Điều kiện quan trọng:** `--check` chỉ là chế độ dự đoán thay đổi, không thay thế được **lượt chạy thật thứ hai**. Các task không hỗ trợ check mode hoặc những tác động từ handler/ứng dụng có thể khiến dự đoán khác thực tế.

## 3. Bài lab độc lập: tạo cấu hình cục bộ rồi chạy lại

Ví dụ sau chạy trên **localhost** và chỉ tạo file trong thư mục `sandbox` bên cạnh playbook. Không cài package, không sửa `/etc`, không chạm vào cloud API và không restart service.

Tạo cấu trúc:

```text
idempotence-lab/
├── site.yml
└── templates/
    └── demo.conf.j2
```

**`site.yml`**

```yaml
---
- name: Thử nghiệm chạy lại không đổi trên localhost
  hosts: localhost
  gather_facts: false
  connection: local

  vars:
    demo_dir: "{{ playbook_dir }}/sandbox"
    demo_port: 8080
    demo_log_level: info

  tasks:
    - name: Bảo đảm thư mục thử nghiệm tồn tại
      ansible.builtin.file:
        path: "{{ demo_dir }}"
        state: directory
        mode: "0755"

    - name: Render file cấu hình từ template
      ansible.builtin.template:
        src: templates/demo.conf.j2
        dest: "{{ demo_dir }}/demo.conf"
        mode: "0644"

    - name: Đặt thông tin triển khai cố định
      ansible.builtin.copy:
        dest: "{{ demo_dir }}/release.txt"
        content: "release=1.0.0\n"
        mode: "0644"

    - name: Hiển thị đường dẫn được quản lý
      ansible.builtin.debug:
        msg: "Thư mục cấu hình: {{ demo_dir }}"
```

**`templates/demo.conf.j2`**

```jinja2
port = {{ demo_port }}
log_level = {{ demo_log_level }}
```

Từ thư mục `idempotence-lab/`, chạy:

```bash
ansible-playbook -i localhost, -c local site.yml --syntax-check
ansible-playbook -i localhost, -c local site.yml --diff
ansible-playbook -i localhost, -c local site.yml --diff
```

`connection: local` được định nghĩa ngay trong play; tùy chọn `-c local` trong lệnh nhấn mạnh rằng không có máy từ xa. Dấu phẩy ở `localhost,` khiến Ansible hiểu đây là danh sách inventory host nội tuyến, không phải tên file inventory.

### 3.1. Kỳ vọng sau lượt đầu

Nếu `sandbox` chưa tồn tại:

- Task `file` tạo thư mục nên báo `changed`.
- Task `template` tạo `demo.conf` nên báo `changed`.
- Task `copy` tạo `release.txt` nên báo `changed`.
- Task `debug` chỉ hiển thị thông tin và thường báo `ok`.

Đoạn recap **minh họa**:

```text
PLAY RECAP ****************************************************************
localhost : ok=4 changed=3 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
```

Nếu thư mục hoặc file đã tồn tại với đúng nội dung từ trước, lượt đầu có thể có số `changed` nhỏ hơn. **Không có yêu cầu lượt đầu bắt buộc phải thay đổi**; điều cần kiểm chứng là trạng thái đã đúng trước khi đánh giá lượt tiếp theo.

### 3.2. Kỳ vọng sau lượt hai

Trong điều kiện không ai sửa `sandbox` và các biến không đổi:

```text
PLAY RECAP ****************************************************************
localhost : ok=4 changed=0 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
```

Không có handler hay task nào cần thay đổi vì:

- Thư mục đã tồn tại với mode đúng.
- File template có cùng nội dung và quyền.
- File release có cùng chuỗi và quyền.
- Task debug không thay đổi hệ thống.

Giá trị `ok=4` và `changed=0` chỉ là kết quả dự kiến cho ví dụ này khi các điều kiện thỏa mãn; output thực tế có thể khác nếu host hoặc tham số khác đi.

### 3.3. Kiểm tra việc phục hồi sau drift

Sau hai lượt chạy thành công, bạn có thể **cố ý sửa file của bài lab** rồi chạy lại:

```bash
# Thực hiện từ thư mục lab trên Linux/WSL
printf 'port = 9999\nlog_level = debug\n' > sandbox/demo.conf
ansible-playbook -i localhost, -c local site.yml --diff
ansible-playbook -i localhost, -c local site.yml --diff
```

Lượt ngay sau khi sửa tay sẽ báo `changed` ở task `template` vì Ansible khôi phục file theo nội dung khai báo. Lượt tiếp theo sẽ trở về `changed=0`. Điều này kiểm chứng cả **khả năng hội tụ** khi có drift và **tính lặp lại không đổi** khi đã hội tụ.

Lệnh sửa tay chỉ dành cho `sandbox/demo.conf` trong bài lab; không thực hiện tương tự trên file production chỉ để thử drift.

## 4. Đọc `PLAY RECAP` đúng cách

Ở cuối lượt chạy, Ansible hiển thị recap theo từng host. Những trường thường gặp:

| Trường | Ý nghĩa | Cách diễn giải trong thử nghiệm |
| --- | --- | --- |
| `ok` | Số task thành công hoặc được tính là hoàn thành | Bao gồm những task báo changed |
| `changed` | Số task báo đã thay đổi | Kỳ vọng bằng 0 ở lượt hai ổn định |
| `unreachable` | Không kết nối được host | Phải xử lý trước khi đánh giá idempotence |
| `failed` | Task thất bại không được xử lý thành công | Kỳ vọng bằng 0 |
| `skipped` | Task bị bỏ qua do điều kiện/check mode | Không đồng nghĩa tác vụ đã được kiểm tra đầy đủ |
| `rescued` | Task lỗi nhưng được xử lý trong `rescue` | Cần xem vì sao có lỗi |
| `ignored` | Lỗi bị bỏ qua theo chính sách | Không nên xem đó là bằng chứng playbook ổn |

Hai điểm quan trọng:

1. **`changed=0` theo từng host** có ý nghĩa hơn tổng số thay đổi của cả batch. Nếu một host vẫn báo `changed=1`, vẫn phải điều tra dù phần lớn host đã ổn.
2. **Không chỉ nhìn recap.** Một task `command` có `changed_when: false` vẫn có thể viết lại file hoặc gọi API ngoài; recap không thể tự chứng minh tác động bên ngoài không xảy ra.

Nếu có nhiều play, cần đọc phạm vi host và từng play/task liên quan. Callback hiển thị và cấu hình pipeline có thể thay đổi cách trình bày output; đừng thiết kế kiểm thử chỉ dựa vào việc tìm một chuỗi trong log mà không kiểm soát phiên bản và định dạng.

## 5. Vì sao các module khai báo trạng thái thường lặp lại tốt?

Nhiều module Ansible biểu diễn một **trạng thái mong muốn** thay vì một câu lệnh không có điều kiện:

```yaml
- name: Bảo đảm thư mục cấu hình tồn tại
  ansible.builtin.file:
    path: /etc/demo-app
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Bảo đảm package được cài đặt
  ansible.builtin.package:
    name: nginx
    state: present

- name: Bảo đảm dịch vụ đang chạy
  ansible.builtin.service:
    name: nginx
    enabled: true
    state: started
```

Giả sử máy Linux có package manager, service name hợp lệ, tài khoản có quyền và cấu hình cho phép, thì:

- `file` chỉ cần thay đổi khi thư mục hoặc thuộc tính của nó khác mục tiêu.
- `package: state=present` chỉ cần cài nếu package chưa tồn tại; nó không tự yêu cầu nâng cấp package khi đã có.
- `service: state=started` yêu cầu khởi động nếu đang dừng, không restart mỗi lần đã chạy.

Đoạn này là ví dụ mô tả module, **không phải playbook tự chứa để chạy trên localhost**: nó thay đổi `/etc`, cài package và quản lý dịch vụ thật. Chỉ chạy trên máy lab phù hợp, có quyền và đã xác nhận tên service.

### `present` khác `latest`

`state: latest` có thể gây thay đổi ở lượt sau nếu repository công bố phiên bản mới hoặc metadata package thay đổi. Đây có thể là **ý định cập nhật hợp lệ**, nhưng không còn là thí nghiệm hai lượt với cùng trạng thái mong muốn nếu nguồn dependency biến động.

Với môi trường yêu cầu tái lập chính xác, hãy xác định chính sách phiên bản package, role và collection, cùng nguồn artifact được chốt; kiểm thử idempotence trên **cùng đầu vào phiên bản**.

## 6. Handler: restart khi cần, không restart ở mọi lượt

Một nguyên nhân khiến playbook “luôn thay đổi” là đặt `state: restarted` trực tiếp trong task chạy mỗi lần:

```yaml
- name: Restart ứng dụng ở mọi lần chạy
  ansible.builtin.service:
    name: demo-app
    state: restarted
```

Module sẽ yêu cầu restart khi task được thực thi, ngay cả khi không có file nào đổi. Cách phù hợp với cấu hình ứng dụng là **để task template thông báo handler khi nội dung thay đổi**.

**`roles/demo_app/tasks/main.yml`**

```yaml
---
- name: Render cấu hình ứng dụng
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
    owner: root
    group: root
    mode: "0644"
  notify: Restart demo app

- name: Bảo đảm dịch vụ chạy
  ansible.builtin.service:
    name: demo-app
    enabled: true
    state: started
```

**`roles/demo_app/handlers/main.yml`**

```yaml
---
- name: Restart demo app
  ansible.builtin.service:
    name: demo-app
    state: restarted
```

Thử nghiệm với host lab có ứng dụng tương ứng:

| Tình huống | Task template | Handler |
| --- | --- | --- |
| Lượt đầu, file chưa có | `changed` | Được notify và chạy ở điểm xử lý |
| Lượt hai, file không đổi | `ok` | Không được notify |
| File bị sửa tay khác template | `changed` | Được notify để ứng dụng nhận cấu hình mới |
| Biến template đổi có chủ đích | `changed` | Được notify vì đầu vào thực sự khác |

**Handler không chạy ngay khi `notify` xuất hiện**; Ansible xử lý tại các mốc flush. Một handler có thể nhận nhiều notification nhưng thường chỉ chạy một lần cho mỗi host trong cùng đợt flush. Nếu health check cần chạy sau restart, đặt nó ở `post_tasks` hoặc dùng `ansible.builtin.meta: flush_handlers` tại mốc được kiểm soát.

Lưu ý: đổi file nhưng ứng dụng tự đọc lại nội dung có thể **không cần restart**. Chỉ thêm notify cho file thật sự yêu cầu reload/restart theo tài liệu ứng dụng.

## 7. Các lệnh `command` và `shell` gây thay đổi giả

`ansible.builtin.command` và `ansible.builtin.shell` thực thi hành động, nên Ansible không luôn biết câu lệnh có thực sự sửa hệ thống hay không. Theo mặc định, một lệnh thành công thường bị đánh dấu `changed`.

Ví dụ dễ gây hiểu nhầm:

```yaml
- name: In thông tin kernel
  ansible.builtin.command: uname -r
```

Lệnh chỉ đọc nhưng task có thể báo `changed` ở mọi lần. Nên dùng module facts phù hợp khi có thể; nếu cần lệnh chỉ đọc, mô tả kết quả đúng:

```yaml
- name: Chỉ đọc phiên bản kernel
  ansible.builtin.command:
    argv:
      - uname
      - -r
  register: kernel_version_result
  changed_when: false
```

**`changed_when: false` chỉ sửa cách báo cáo.** Nó không tự biến một lệnh ghi file thành hành động idempotent. Nếu câu lệnh tạo tài nguyên, phải kiểm tra điều kiện thực tế hoặc thay bằng module khai báo.

### Dùng `creates` để tránh tạo lại file

Ví dụ trên Linux lab:

```yaml
- name: Tạo marker một lần
  ansible.builtin.command:
    argv:
      - /usr/bin/touch
      - "{{ demo_dir }}/setup.complete"
    creates: "{{ demo_dir }}/setup.complete"
```

Nếu file `setup.complete` đã tồn tại, Ansible không chạy lại lệnh. Với yêu cầu phức tạp, chỉ kiểm tra marker có thể chưa đủ; marker tồn tại không chứng minh mọi bước setup đã đúng. Nếu có module chuyên dụng quản lý tài nguyên, ưu tiên module đó.

`removes` có thể dùng cho lệnh chỉ nên chạy khi một đường dẫn còn tồn tại; lựa chọn phụ thuộc hành động cần thực hiện.

### Không lặp một lệnh append không có điều kiện

Đoạn sau làm file dài thêm mỗi lần:

```yaml
- name: Sai - nối dòng cấu hình mỗi lần
  ansible.builtin.shell: "echo 'max_clients=50' >> /etc/demo-app.conf"
```

Thay bằng module có hiểu biết về trạng thái file:

```yaml
- name: Bảo đảm có đúng dòng cấu hình
  ansible.builtin.lineinfile:
    path: /etc/demo-app.conf
    regexp: '^max_clients='
    line: 'max_clients=50'
    create: true
    mode: "0644"
```

Nếu cấu hình là một file do Ansible quản lý hoàn toàn, `template` thường rõ ràng hơn việc sửa từng dòng. Với file có cấu trúc phức tạp (JSON, XML), chọn module hoặc template phù hợp để tránh tạo nội dung không hợp lệ.

## 8. Biến động trong template khiến file đổi ở mọi lần

Jinja2 là công cụ hữu ích để tạo nội dung từ inventory, role defaults và biến theo môi trường. Tuy nhiên, nếu đưa **thời điểm hiện tại hoặc giá trị ngẫu nhiên** vào file được quản lý, mỗi lần render có thể tạo byte khác nhau.

Ví dụ không ổn định:

```jinja2
service_name = demo-api
generated_at = {{ now().isoformat() }}
```

Lượt hai vẫn có thể báo `changed` vì `generated_at` khác lượt đầu, dù yêu cầu cấu hình ứng dụng không đổi.

Nếu cần trường phiên bản để truy vết, truyền **giá trị ổn định** từ pipeline:

```yaml
# group_vars/api.yml
demo_release_version: '1.2.3'
```

```jinja2
service_name = demo-api
release_version = {{ demo_release_version }}
```

Khi `demo_release_version` không đổi, file cũng không cần thay đổi. Khi phiên bản tăng thật, thay đổi được báo là hợp lệ.

Những nguồn dữ liệu dễ làm template biến động khác gồm:

- `ansible_date_time` hoặc thời gian thực được chèn vào nội dung.
- `lookup('pipe', 'date ...')`, giá trị ngẫu nhiên hoặc UUID tạo mới ở mỗi lượt.
- Danh sách đọc từ API không có thứ tự ổn định rồi render theo thứ tự trả về.
- Đầu ra một lệnh đọc file chứa metadata tạm thời.
- Biến secret tự xoay vòng, kết quả service discovery hoặc giá trị mặc định không được chốt.

**Giải pháp:** tách **metadata quan sát** khỏi **nội dung cấu hình mong muốn**; nếu trình tự danh sách không quan trọng về ngữ nghĩa, hãy cân nhắc `sort` trước khi render. Với dữ liệu thật sự thay đổi mỗi lượt (ví dụ token rotation theo chính sách), phải chấp nhận rằng lượt hai không còn cùng bộ đầu vào của phép thử.

## 9. Phân biệt `--check --diff` với chạy lại thật

Các lệnh có tác dụng khác nhau:

| Lệnh | Mục tiêu | Giới hạn |
| --- | --- | --- |
| `--syntax-check` | Phát hiện lỗi cấu trúc và phân tích playbook | Không chứng minh ứng dụng chạy đúng |
| `--list-hosts` | Xác nhận phạm vi host | Không kiểm tra cấu hình hiện tại |
| `--check` | Dự đoán task nào sẽ thay đổi trong check mode | Module không hỗ trợ có thể bỏ qua hoặc dự đoán khác |
| `--diff` | Hiển thị khác biệt ở task hỗ trợ | Có thể lộ bí mật |
| **Chạy thật lần 1** | Đưa host về trạng thái mong muốn | Có thể thay đổi hệ thống |
| **Chạy thật lần 2** | Kiểm tra không cần thay đổi thêm | Chỉ có ý nghĩa khi đầu vào/trạng thái được giữ ổn định |

Ví dụ với inventory staging đã được cấu hình:

```bash
ansible-playbook -i inventories/staging/hosts.yml site.yml --list-hosts
ansible-playbook -i inventories/staging/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml site.yml --check --diff
ansible-playbook -i inventories/staging/hosts.yml site.yml --limit staging-01
ansible-playbook -i inventories/staging/hosts.yml site.yml --limit staging-01
```

Hai lệnh cuối là **thực thi thật**, dùng để kiểm chứng idempotence trên host staging được cấp quyền. Một số tác vụ có `check_mode: false` có thể chạy thật ngay cả khi playbook gọi `--check`; phải kiểm tra nội dung playbook trước khi xem chế độ kiểm tra là “không thay đổi”.

**Lưu ý bảo mật:** `--diff` đối với file chứa token hoặc password có thể in ra thông tin nhạy cảm. Dùng Ansible Vault/secret manager, `no_log: true` ở tác vụ cần thiết, và bảo vệ output CI. Vault bảo vệ bí mật lúc lưu trữ, không tự ngăn mọi cách làm lộ secret khi task thực thi.

## 10. Tự xác minh trạng thái mà không sửa tài nguyên

Đánh giá `changed=0` là một tín hiệu. Để kiểm tra file thật đúng nội dung, có thể dùng những task **chỉ đọc** như `stat`, `slurp` và `assert`.

Ví dụ `verify.yml` sử dụng lại cấu hình từ bài lab mục 3:

```yaml
---
- name: Kiểm chứng file lab sau khi playbook đã hội tụ
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    demo_dir: "{{ playbook_dir }}/sandbox"
    demo_port: 8080
    demo_log_level: info

  tasks:
    - name: Thu thập thông tin file cấu hình
      ansible.builtin.stat:
        path: "{{ demo_dir }}/demo.conf"
        checksum_algorithm: sha1
      register: demo_conf_stat

    - name: Kiểm tra file tồn tại với mode đúng
      ansible.builtin.assert:
        that:
          - demo_conf_stat.stat.exists
          - demo_conf_stat.stat.isreg
          - demo_conf_stat.stat.mode == '0644'

    - name: Đọc nội dung file
      ansible.builtin.slurp:
        src: "{{ demo_dir }}/demo.conf"
      register: demo_conf_raw

    - name: So sánh với template dự kiến
      ansible.builtin.assert:
        that:
          - (demo_conf_raw.content | b64decode) == lookup('ansible.builtin.template', 'templates/demo.conf.j2')
        fail_msg: "Nội dung file khác template với cùng bộ biến"
```

Chạy:

```bash
ansible-playbook -i localhost, -c local verify.yml
```

Đây là kiểm tra **trạng thái file** và thường không thay đổi host. Nó chứng minh file đọc được khớp nội dung template theo bộ biến cung cấp trong bài lab. Nó **không tự đo được** hành vi một task khác chạy `command`, một dịch vụ ngoài hệ thống hay thay đổi cloud API.

Ở môi trường có file nhạy cảm, không in trực tiếp `slurp.content`, kết quả `b64decode` hoặc secret trong log. Với file text lớn hoặc binary, có thể so sánh checksum được tính nhất quán thay vì đọc toàn bộ vào output.

## 11. Kiểm chứng tính lặp lại trong roles, collections và nhiều host

Ở dự án thật, playbook có thể gọi nhiều role từ collection, nạp biến qua inventory và vận hành hàng chục host. Một số quy tắc giúp phép thử có ý nghĩa:

### 11.1. Cố định bộ đầu vào

Trong hai lượt, giữ nguyên:

- Commit playbook, role và template.
- Phiên bản collection từ `requirements.yml`.
- Inventory và nhóm host được chọn.
- Biến Jinja2, `group_vars`, `host_vars`, extra vars và Vault secrets.
- Phiên bản package/image hoặc chính sách repository đang được dùng nếu chúng ảnh hưởng kết quả.
- Điều kiện bên ngoài đủ ổn định, ví dụ API trả về danh sách có thứ tự hoặc dữ liệu đã chuẩn hóa.

Đừng đánh giá task báo `changed` là lỗi idempotence khi CI tự động cấp token mới giữa hai lượt hoặc host vừa nhận một thay đổi hợp lệ từ người quản trị.

### 11.2. Xem kết quả theo từng host

Ví dụ play:

```yaml
---
- name: Áp cấu hình API theo từng đợt
  hosts: api
  become: true
  serial: 1

  roles:
    - role: api_base

  post_tasks:
    - name: Kiểm tra endpoint sau cấu hình
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ api_listen_port }}/health"
        status_code: 200
      register: health_result
      retries: 5
      delay: 2
      until: health_result.status == 200
```

Trong hệ thống thật, role phải cài và quản lý một ứng dụng có endpoint `/health` tương ứng. `serial: 1` giới hạn batch; host có thay đổi cần được kiểm chứng trước khi mở rộng. **Bài kiểm chứng idempotence phải được thực hiện với cùng tập host ở hai lượt**, không so sánh lượt một trên staging-01 với lượt hai trên staging-02.

Tác vụ `uri` là phép kiểm tra readiness. Nếu health trả về 200, nó thường báo `ok`; tuy nhiên sức khỏe ứng dụng và khả năng lặp lại không đổi là hai tiêu chí riêng.

### 11.3. Vai trò của Molecule và CI

Một pipeline chất lượng có thể có các nhóm kiểm tra:

1. Lint cú pháp YAML và quy tắc Ansible.
2. Kiểm thử role trên một máy/VM/container test phù hợp với hệ điều hành mục tiêu.
3. Chạy converge để đưa máy về trạng thái mong muốn.
4. Chạy lại converge trên cùng trạng thái và kiểm tra có thay đổi ngoài mong đợi hay không.
5. Chạy verify để xác nhận file, service và health.
6. Kiểm tra các nhánh điều kiện theo inventory và phiên bản Ansible/collection được hỗ trợ.

Các công cụ như **Molecule** có thể hỗ trợ vòng đời converge/verify/idempotence tùy phiên bản và driver. Hãy đối chiếu cú pháp thực tế của toolchain đang dùng; bản chất phép thử vẫn là **chạy lại trên cùng trạng thái đã hội tụ và đánh giá thay đổi**.

Khi tự động hóa, nên sử dụng dữ liệu kết quả có cấu trúc/callback được chuẩn hóa để phát hiện task changed theo host, thay vì chỉ tìm chuỗi `changed=0` trong một file log mà không kiểm tra định dạng. Cấu hình CI phải báo thất bại nếu có task changed ngoài danh sách ngoại lệ đã được giải thích.

## 12. Khi nào `changed=0` không phải tiêu chí tuyệt đối?

Với phần lớn cấu hình khai báo ổn định, `changed=0` ở lượt hai là mục tiêu hợp lý. Một số loại công việc có ngữ nghĩa khác:

| Loại tác vụ | Vì sao có thể changed mỗi lượt? | Hướng kiểm tra |
| --- | --- | --- |
| Rotation token/chứng chỉ theo chính sách | Đầu vào bí mật thay đổi thật | Cố định input trong bài thử hoặc tách kiểm thử rotation |
| Audit ghi sự kiện bên ngoài | Mỗi lần chạy chủ động thêm bản ghi | Không dùng changed làm đại diện trạng thái host; kiểm tra nghiệp vụ |
| Deployment tạo build ID mới | Pipeline cấp giá trị mới ở mỗi lượt | Pin version/build ID khi thử idempotence |
| Task dùng `command` không có điều kiện | Module không biết trạng thái thực | Dùng module trạng thái hoặc `creates`/`removes`/điều kiện |
| Task gửi lệnh reload vô điều kiện | Ý định task là yêu cầu hành động mỗi lượt | Chuyển reload/restart sang handler |
| Kiểm tra dùng script nhưng luôn báo changed | Báo cáo changed chưa chính xác | Dùng `changed_when: false` **chỉ nếu thực sự không sửa trạng thái** |
| Công cụ ngoài tự cập nhật metadata | Trạng thái hệ thống bị thay đổi ngoài Ansible | Kiểm tra drift và xác định nguồn sự thật |

Nếu một task thật sự phải làm điều gì đó ở mọi lần (ví dụ kiểm tra kết nối hoặc ghi nhật ký audit), có thể thiết kế/đánh giá task đó riêng, không nên chỉ ép tất cả `changed` về 0 để báo cáo đẹp.

### Drift được sửa trong lượt chạy không phải lỗi

Giả sử sau lượt đầu, hệ thống giám sát hoặc một người quản trị sửa file do Ansible quản lý. Lượt sau `template` báo `changed` và sửa lại file đúng. Kết quả đó thể hiện **Ansible đang hội tụ về mục tiêu**. Hãy chạy tiếp một lượt với đầu vào ổn định để xem có còn thay đổi thừa hay không.

Từ góc nhìn vận hành, cần giải quyết **nguồn gây drift** nếu tác vụ của nhiều hệ thống liên tục ghi đè cùng một tài nguyên.

## 13. Tìm nguyên nhân khi lượt hai vẫn báo `changed`

Cách điều tra theo thứ tự:

1. **Xác định task và host:** ghi nhận tên task, tên host và module gây `changed`, không chỉ nhìn tổng recap.
2. **Kiểm tra dữ liệu đầu vào:** inventory, extra vars, Vault, ngày giờ, package version, service discovery có khác không?
3. **Kiểm tra task thật sự làm gì:** thay file, sửa mode/owner, chạy lệnh, gọi API hay restart service?
4. **Xem `--diff` khi an toàn:** so sánh nội dung file hoặc thuộc tính; không xuất diff chứa secret.
5. **Đọc tài liệu module:** hiểu chế độ check, behavior của `changed` và mức hỗ trợ idempotence.
6. **Sửa nguyên nhân:** chuyển sang module trạng thái, thêm hợp đồng biến ổn định, sửa template, hoặc đặt handler phù hợp.
7. **Chạy lại hai lượt:** sau khi sửa và hội tụ, xác nhận kết quả ổn định trở lại.

Bảng chẩn đoán nhanh:

| Hiện tượng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Template báo changed mọi lần | Có timestamp/UUID hoặc thứ tự dữ liệu không ổn định | Loại dữ liệu biến động, dùng version ổn định, sắp xếp khi phù hợp |
| File luôn đổi mode/owner | Tác vụ khác hoặc hệ thống khác sửa thuộc tính | Xác định nguồn sự thật, chỉnh quyền nhất quán |
| Task `command` luôn changed | Không có phát hiện trạng thái | Dùng module tương ứng, `creates` hoặc `changed_when` đúng thực tế |
| Task `shell` nối thêm dòng mỗi lần | Không kiểm tra nội dung hiện có | Dùng `lineinfile` hoặc `template` |
| Service restart mọi lần | Dùng `state: restarted` vô điều kiện | Đưa vào handler, notify khi cấu hình cần áp dụng |
| Package nâng cấp ở lượt sau | Dùng `latest` và repository xuất bản bản mới | Pin/đánh giá phiên bản, giữ cùng nguồn package |
| Một vài host changed nhưng đa số ok | Drift riêng host hoặc biến host/group khác | Điều tra theo host và mức ưu tiên biến |
| Chỉ có `check mode` khác chạy thật | Module dự đoán thay đổi hoặc skip | Kiểm thử thật trên môi trường được phép |
| Recap 0 changed nhưng file sai | Task không quản lý tài nguyên đó hoặc báo changed sai | Dùng verify/readiness và kiểm tra hợp đồng cấu hình |
| Tác vụ ổn nhưng API fail sau triển khai | Thiếu health check hoặc dependency chưa sẵn sàng | Kiểm tra service, kết nối và endpoint nghiệp vụ |

## 14. Những sai lầm khi viết test idempotence

### 14.1. Dùng lượt chạy thứ hai trên môi trường khác

Nếu lượt đầu là development nhưng lượt sau là production, khác biệt output là bình thường. Phép thử chỉ hợp lệ khi **cùng host và cùng cấu hình mong muốn**.

### 14.2. Dùng `--check` thay cho lượt thứ hai

Check mode mô phỏng và có thể bỏ qua tác vụ hoặc không dự đoán chính xác thay đổi của command, cloud API và những tài nguyên chưa tồn tại. Cần **hai lần chạy thực tế trên môi trường kiểm thử** nếu muốn xác minh hành vi thật.

### 14.3. Đặt `changed_when: false` lên mọi task

Làm vậy chỉ che đi tín hiệu, không ngăn tác dụng phụ. Nếu lệnh luôn restart dịch vụ, việc báo `ok` không làm dịch vụ ít restart hơn.

### 14.4. Không kiểm tra trạng thái cuối

Một script có thể chỉ báo `ok` nhưng không tạo file hoặc dịch vụ bị chết. Idempotence cần được kiểm tra song song với **correctness**: file đúng nội dung/quyền, service chạy và endpoint đạt health.

### 14.5. Dùng chung host production cho bài thử không kiểm soát

Hai lượt chạy thật có thể tạo thay đổi hoặc gián đoạn ở lượt đầu. Dùng môi trường lab/staging, hạn chế inventory/host, xem `--check --diff` và phối hợp thời điểm triển khai theo chính sách của tổ chức.

## 15. Bài tập thực hành

**Bài 1 — Hai lượt cơ bản.** Tạo `site.yml` và template từ mục 3. Chạy playbook hai lượt trên localhost, ghi recap ở từng lượt. Giải thích vì sao lượt một có thể `changed>0` nhưng lượt hai nên `changed=0`.

**Bài 2 — Sửa drift.** Chỉnh `sandbox/demo.conf` sang giá trị khác trong bài lab. Chạy lại playbook, xác định task phục hồi file và chứng minh lượt kế tiếp không đổi.

**Bài 3 — Tìm thay đổi giả.** Thêm task `command: uname -r`. Quan sát recap lượt hai, sau đó khai báo `changed_when: false` cho task thực sự chỉ đọc. Giải thích vì sao cách này chỉ phù hợp khi lệnh không sửa trạng thái.

**Bài 4 — Chuyển shell sang module trạng thái.** Tạo một file thử bằng cách append cùng dòng hai lượt. Thay bằng `lineinfile` hoặc `copy/template` rồi kiểm tra file không còn bị thêm dòng mỗi lần.

**Bài 5 — Template có thời gian.** Thêm `generated_at = {{ now().isoformat() }}` vào template lab và chạy hai lần. Thay bằng `demo_release_version` cố định, chạy lại và so sánh recap.

**Bài 6 — Handler và service.** Trên VM lab có một service được phép quản lý, đặt restart vào handler được notify từ template. Chạy hai lượt, xác định điều kiện khiến handler chạy hoặc không chạy.

**Bài 7 — Thử nghiệm trên nhiều host.** Dùng một nhóm VM staging được phép, giữ inventory và vars cố định, chạy playbook với `--limit` hoặc `serial` phù hợp. So sánh `changed` theo từng host; điều tra nếu chỉ một máy có drift.

**Bài 8 — Kiểm chứng kết quả.** Dùng `stat`, `slurp` và `assert` để kiểm tra mode, checksum hoặc nội dung của file sau khi hội tụ. Giải thích vì sao số `changed=0` không đủ chứng minh tính đúng đắn.

### Câu hỏi tự đánh giá

1. Một playbook `failed=0` ở mọi lần chạy có nhất thiết idempotent không?
2. Vì sao lượt đầu có thể `changed>0` nhưng lượt hai kỳ vọng `changed=0`?
3. Khi file bị sửa tay giữa hai lượt, `changed=1` ở lượt sau nói lên điều gì?
4. `state: started` khác `state: restarted` như thế nào trong phép thử?
5. `changed_when: false` có thể che giấu tác dụng phụ của lệnh ra sao?
6. Vì sao timestamp trong Jinja2 có thể khiến template đổi mỗi lần?
7. Khi nào `creates` phù hợp với `command`, và giới hạn của marker file là gì?
8. `--check --diff` giúp chuẩn bị điều gì nhưng chưa chứng minh được điều gì?
9. Vì sao cần giữ nguyên inventory, biến, version package/collection và nguồn dữ liệu khi so sánh hai lượt?
10. Ngoài recap, nên kiểm tra gì để khẳng định một dịch vụ thực sự đúng trạng thái?

## Ghi nhớ

- **Idempotence** là khả năng áp dụng lại cùng cấu hình trên trạng thái đã hội tụ mà **không tạo thay đổi thừa**.
- **Hai lần chạy thật trên cùng host và cùng đầu vào**, kèm kiểm tra trạng thái sau lượt đầu, là phép thử cốt lõi.
- **`changed=0` ở lượt hai** là tín hiệu tốt nhưng phải đi cùng `failed=0` và xác minh file, service, health thực tế.
- **Module khai báo trạng thái, biến ổn định và handlers** thường giúp playbook lặp lại an toàn hơn so với shell/command không điều kiện.
- **Drift được khôi phục là thay đổi có lý do**; kiểm tra thêm một lượt sau khi đã hội tụ để phân biệt với thay đổi lặp thừa.
- **Inventory, Vault, check mode, diff, CI và thử nghiệm trên staging** giúp đưa tính idempotent vào quy trình quản lý nhiều máy nhất quán.
