# Phân biệt kiểm tra cú pháp, kiểm tra phong cách và kiểm chứng hành vi

Trong quản lý hạ tầng bằng Ansible, một playbook có thể **đúng cú pháp** nhưng không tuân thủ quy ước của nhóm; một playbook vượt qua cả kiểm tra cú pháp và phong cách vẫn có thể cấu hình sai máy, ghi sai tệp hoặc không đạt trạng thái mong muốn. Vì vậy, việc kiểm thử Ansible cần chia thành các lớp có **mục đích, công cụ và bằng chứng khác nhau**.

Bài thuộc chương **Kiểm thử** của lộ trình tự động hóa cấu hình hạ tầng bằng Ansible. Trọng tâm là phân biệt:

1. **Kiểm tra cú pháp (*syntax checking*):** Ansible có thể nạp và phân tích cấu trúc playbook hay không?
2. **Kiểm tra phong cách và quy tắc tĩnh (*linting/static analysis*):** cách viết có phù hợp quy ước và tránh những kiểu cấu hình dễ gây lỗi không?
3. **Kiểm chứng hành vi (*behavior verification*):** sau khi chạy, máy đích có thực sự đạt trạng thái yêu cầu, ổn định khi chạy lại và không gây tác động ngoài phạm vi không?

Ba lớp hỗ trợ nhau. **Đạt lớp trước chưa tự động bảo đảm đạt lớp sau**; đồng thời một kết quả thất bại cần được diễn giải đúng lớp để xử lý hiệu quả.

## 1. So sánh ba lớp kiểm tra

| Tiêu chí | Kiểm tra cú pháp | Kiểm tra phong cách | Kiểm chứng hành vi |
| --- | --- | --- | --- |
| Câu hỏi chính | Ansible đọc được cấu trúc tài liệu và lời gọi module không? | Playbook có tuân thủ quy tắc chất lượng và cách dùng module an toàn không? | Thiết bị/host có đạt trạng thái mong muốn sau khi chạy không? |
| Công cụ tiêu biểu | `ansible-playbook --syntax-check` | `ansible-lint`; có thể kết hợp `yamllint` | `ansible-playbook` chạy thật, `stat`, `assert`, `uri`, tests của role/collection, Molecule khi phù hợp |
| Có cần host kết nối? | Thường không, nhưng cần môi trường nạp playbook, collection, role và biến cơ bản phù hợp. | Thường không; có thể cần collection, role và môi trường phân tích phù hợp. | Thường có: host lab, container, VM hoặc hệ thống thử nghiệm mô phỏng môi trường thật. |
| Có sửa host? | Không. | Không nếu chỉ chạy lint đọc; `ansible-lint --fix` là thao tác sửa mã và cần kiểm soát riêng. | Có thể có ở bước triển khai; các bước kiểm chứng `stat`/`assert`/`uri` có thể thiết kế chỉ đọc. |
| Đầu ra điển hình | Lỗi cú pháp, lỗi nạp nội dung, hoặc thông báo thành công. | Danh sách rule vi phạm, mức nghiêm trọng và vị trí file. | Kết quả trạng thái thực, test pass/fail, thay đổi, sai lệch hoặc sự cố vận hành. |
| Giới hạn quan trọng | Không chứng minh logic đúng hoặc tài nguyên đích tồn tại. | Không biết đầy đủ trạng thái runtime và yêu cầu nghiệp vụ. | Chỉ chứng minh các điều kiện thực sự được kiểm thử trên môi trường và thời điểm cụ thể. |

Ví dụ: playbook ghi banner vào `/etc/motdd` thay vì `/etc/motd` có thể **đúng YAML**, gọi đúng module, qua lint, nhưng vẫn **sai hành vi** vì ghi nhầm đường dẫn. Đó là lý do cần một phép kiểm tra độc lập đọc lại đúng đích mà yêu cầu đặt ra.

```mermaid
flowchart TD
    A["Git: playbook / role / inventory"] --> B["1. Syntax check"]
    B -->|Pass| C["2. Lint / static rules"]
    B -->|Fail| X["Sửa cú pháp, tên module, cấu trúc"]
    C -->|Pass| D["3. Check mode + xem thay đổi"]
    C -->|Fail| Y["Sửa quy ước và vấn đề tĩnh"]
    D --> E["4. Triển khai lên môi trường lab"]
    E --> F["5. Verify hành vi và idempotency"]
    F -->|Pass| G["Review, triển khai theo phạm vi"]
    F -->|Fail| Z["Điều tra logic / runtime / dữ liệu"]
```

Sơ đồ thể hiện **thứ tự khuyến nghị** để giảm chi phí và rủi ro. `--check` là một bước đánh giá thay đổi có giới hạn, **không thay cho kiểm chứng hành vi** ở bước 4–5.

## 2. Kiểm tra cú pháp với `ansible-playbook --syntax-check`

Ansible playbook là YAML nhưng **YAML hợp lệ chưa chắc là playbook Ansible hợp lệ**. Một file YAML có thể chứa cấu trúc key sai, thiếu dấu gạch đầu dòng trước task, dùng tên module không tìm thấy hoặc đặt thuộc tính Ansible vào vị trí không hợp lệ.

Cú pháp lệnh thường dùng:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
```

Bước này yêu cầu Ansible phân tích playbook và những nội dung cần nạp. Kết quả thành công thường chỉ hiển thị tên playbook đã được kiểm tra. **Không có kết nối SSH, không cài package, không thực thi task trên host đích**.

### Những lỗi thường được phát hiện

Ví dụ cố tình sai thụt lề YAML:

```yaml
---
- name: Cấu hình máy lab
  hosts: lab
  tasks:
    - name: Ghi thông báo
      ansible.builtin.copy:
        dest: /var/tmp/ansible-training-banner.txt
       content: "Hello from Ansible"
```

Dòng `content` không cùng mức thụt lề với `dest` nên trình phân tích YAML sẽ báo lỗi. Một lỗi khác là đặt `task:` thay vì `tasks:`, hoặc gọi collection/module không được cài đúng môi trường.

Tuy nhiên, `--syntax-check` **không xác nhận**:

- Host có thể kết nối qua SSH/WinRM/network_cli hay có quyền nâng cao không.
- Thư mục đích, file nguồn hoặc thiết bị thật có tồn tại không.
- Biến được kết xuất lúc chạy có đúng giá trị với mọi host không.
- Module có thực sự đưa hệ thống về trạng thái yêu cầu không.
- Handler có được kích hoạt đúng lúc và có làm gián đoạn dịch vụ không.
- Bí mật từ Vault, API token hay thư viện runtime có hợp lệ không.

Một số tham chiếu động hoặc biến chỉ được tính khi task chạy nên có thể chưa lộ lỗi tại thời điểm phân tích. Ngược lại, kiểm tra cú pháp có thể thất bại do thiếu **role, collection hoặc plugin** trên control node dù YAML viết đúng. Vì vậy, trong CI nên **cài dependencies được khóa phiên bản** trước khi kiểm tra để kết quả có thể tái lập.

### YAML parser khác kiểm tra cú pháp Ansible

`yamllint` kiểm tra cú pháp và định dạng YAML theo bộ quy tắc YAML của nó. `ansible-playbook --syntax-check` kiểm tra khả năng nạp playbook theo ngữ nghĩa của Ansible. Chúng có phần giao nhau nhưng mục tiêu không đồng nhất:

```bash
yamllint site.yml
ansible-playbook -i inventory.ini site.yml --syntax-check
```

Có thể đặt quy tắc `yamllint` phù hợp quy ước của repository, nhưng không nên coi thông báo “YAML hợp lệ” là bằng chứng playbook gọi module đúng.

## 3. Kiểm tra phong cách với `ansible-lint`

**Ansible Lint** là công cụ phân tích tĩnh dành cho playbook, role, tasks và các nội dung Ansible được hỗ trợ. Công cụ dùng tập rule để phát hiện các kiểu mã dễ gây lỗi hoặc khó bảo trì: đặt tên task thiếu rõ ràng, gọi module thiếu FQCN, lạm dụng `shell` thay module chuyên dụng, thiếu quyền file có chủ đích, dùng cấu trúc YAML không nhất quán và các vấn đề tùy profile/rule phiên bản.

Lệnh cơ bản:

```bash
ansible-lint site.yml
```

Với nhiều file:

```bash
ansible-lint site.yml verify.yml
```

Cài `ansible-lint` riêng trên control node hoặc môi trường CI bằng cách được nhóm quản trị cho phép; nó **không được bảo đảm có sẵn** chỉ vì `ansible-playbook` có thể chạy. Kiểm tra phiên bản bằng `ansible-lint --version`. Các rule và profile có thể thay đổi khi nâng phiên bản, nên cần khóa bộ công cụ trong pipeline nếu muốn kết quả ổn định.

### Ví dụ cú pháp hợp lệ nhưng khó bảo trì

Đoạn dưới đây **cố tình chưa theo quy ước**:

```yaml
- name: Ghi file banner
  copy:
    dest: /var/tmp/ansible-training-banner.txt
    content: "hello"
```

Ansible có thể hiểu tên ngắn `copy`, nhưng lint có thể cảnh báo cần FQCN `ansible.builtin.copy`. Khi không khai báo `mode`, rule liên quan quyền file cũng có thể cảnh báo vì quyền đầu ra có thể phụ thuộc vào trạng thái tệp và `umask`. Việc sửa theo hướng rõ ràng:

```yaml
- name: Ghi banner của máy lab với quyền xác định
  ansible.builtin.copy:
    dest: /var/tmp/ansible-training-banner.txt
    content: "hello\n"
    mode: "0644"
```

Bản sửa thể hiện ý định và giúp code review. Tuy nhiên, **lint pass vẫn không chứng minh file được tạo ở đúng host hoặc nội dung đúng yêu cầu**.

### Phong cách, an toàn tĩnh và logic ứng dụng

Cần phân biệt ba nhóm phát hiện:

| Nhóm phát hiện | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Phong cách/khả năng đọc** | Tên task không mô tả hành động, thiếu FQCN. | Giúp dự án dễ hiểu và đồng nhất. |
| **Rủi ro khi viết task** | Thiếu `mode`, dùng `shell` thay `package`, lệnh không idempotent. | Phát hiện dấu hiệu có thể gây lỗi hoặc thay đổi lặp lại. |
| **Logic/runtime** | Đúng module nhưng sai `dest`, thiếu dependency hệ điều hành, app health không đạt. | Phải xác minh bằng yêu cầu độc lập và kết quả trên hệ thống thử nghiệm. |

Không phải mọi cảnh báo đều là bug runtime. Có trường hợp ngoại lệ hợp lệ, nhưng nên ghi rõ lý do và hạn chế việc tắt rule diện rộng. Không dùng `ansible-lint --fix` một cách tự động trong bước kiểm tra chỉ đọc vì tùy chọn này **thay đổi source code**; nếu sử dụng, cần review diff và chạy lại kiểm tra.

## 4. Kiểm chứng hành vi là gì?

**Kiểm chứng hành vi** nghĩa là thiết lập một tình huống thử, thực thi Ansible ở môi trường phù hợp rồi **quan sát trực tiếp trạng thái kết quả** để so sánh với yêu cầu. Ví dụ một role web server phải tạo file cấu hình, khởi chạy dịch vụ, mở cổng cho phép và trả HTTP đúng; một playbook quản lý mạng phải bảo đảm cấu hình mong muốn và xác nhận trạng thái vận hành.

Bốn nhóm câu hỏi quan trọng:

1. **Convergence:** sau lần chạy đầu, trạng thái thực có hội tụ về trạng thái khai báo không?
2. **Idempotency:** chạy lại với cùng đầu vào có tránh thay đổi không cần thiết không?
3. **Regression:** thay đổi playbook/role có làm hỏng hành vi đã kiểm tra trước đó không?
4. **Failure/rollback:** khi dependency hoặc bản triển khai lỗi, có phát hiện đúng và phục hồi theo hợp đồng không?

Để kiểm chứng đáng tin cậy, điều kiện test phải nói rõ **cái gì được chấp nhận**, như nội dung tệp, mode, port, response, schema dữ liệu hoặc hành vi triển khai. Chỉ đọc recap `failed=0` là chưa đủ, vì playbook có thể chạy thành công nhưng cấu hình **đúng cách ở sai đích**.

### Phân biệt chạy thử và kiểm chứng thật

```bash
ansible-playbook -i inventory.ini site.yml --check --diff
```

`--check` yêu cầu module hỗ trợ **dự đoán** thay đổi; `--diff` hiển thị khác biệt khi module có hỗ trợ. Đây là một lớp đánh giá nguy cơ trước triển khai, nhưng:

- Không phải mọi module đều hỗ trợ check mode hay diff mode.
- Nếu task trước dự kiến tạo package/file nhưng thực tế chưa tạo, task sau có thể không có điều kiện để mô phỏng chính xác.
- `changed=0` không chứng minh toàn bộ host đúng nếu có task bị skip hoặc phạm vi không đầy đủ.
- `--diff` có thể lộ bí mật đã được Ansible giải mã; cần bảo vệ log và dùng `no_log` ở tác vụ thích hợp.
- `--check` không cung cấp bằng chứng rằng dịch vụ thực sự khởi động hay ứng dụng trả kết quả đúng sau khi triển khai.

**Test hành vi** phải bao gồm một lần thực thi thật ở host thử nghiệm phù hợp, sau đó đọc lại trạng thái và đối chiếu các điều kiện được định nghĩa.

## 5. Thực hành toàn bộ ba lớp trên một playbook nhỏ

Ví dụ dưới đây chạy trên máy **Linux lab** có SSH, Python và quyền ghi vào `/var/tmp`. Tập tin được quản lý chỉ chứa một thông báo công khai; không có thao tác cài package hoặc restart dịch vụ. Cách lựa chọn này giúp tập trung vào sự khác nhau giữa ba lớp kiểm tra.

### 5.1. Cấu trúc dự án

```text
ansible-testing-lab/
├── inventory.ini
├── group_vars/
│   └── all.yml
├── deploy.yml
└── verify.yml
```

**`inventory.ini`**:

```ini
[lab]
lab01.example.internal ansible_user=automation
```

Thay `lab01.example.internal` và tài khoản `automation` bằng host thử nghiệm bạn có quyền vận hành.

**`group_vars/all.yml`**:

```yaml
---
lab_banner_text: "Managed by Ansible - lab"
lab_banner_path: /var/tmp/ansible-training-banner.txt
```

Hai biến này đại diện cho **cấu hình mong muốn**. Với một hệ thống nhiều host, chúng có thể nằm trong `group_vars` hoặc `host_vars` theo inventory; cần giữ nhất quán môi trường và biến được dùng trong lần deploy và lần verify.

### 5.2. Playbook đưa host về trạng thái mong muốn

**`deploy.yml`**:

```yaml
---
- name: Triển khai banner trên máy Linux lab
  hosts: lab
  gather_facts: false

  tasks:
    - name: Tạo banner có nội dung và quyền xác định
      ansible.builtin.copy:
        dest: "{{ lab_banner_path }}"
        content: "{{ lab_banner_text }}\n"
        mode: "0644"
      register: banner_deploy

    - name: Thông báo trạng thái tác vụ ghi file
      ansible.builtin.debug:
        msg: "Banner changed={{ banner_deploy.changed | bool }}"
```

`ansible.builtin.copy` xác định nội dung và quyền file cần đạt. Với cùng đầu vào và file đích không bị tác động từ bên ngoài, lần chạy sau thường trả `changed=false`. Nếu sai nội dung hoặc quyền, task sẽ cập nhật để hội tụ.

**Không tự thêm `become: true`** trong ví dụ này, vì `/var/tmp` thường cho phép người dùng thông thường tạo file. Trên máy lab đã có file trùng tên do chủ sở hữu khác tạo, quyền có thể khiến tác vụ không ghi được; đó là giới hạn của điều kiện thử nghiệm, không phải lý do tự nâng đặc quyền mà không xem xét.

### 5.3. Playbook kiểm chứng đọc lại trạng thái

**`verify.yml`**:

```yaml
---
- name: Kiểm chứng banner thực tế trên máy Linux lab
  hosts: lab
  gather_facts: false

  tasks:
    - name: Đọc metadata của banner
      ansible.builtin.stat:
        path: "{{ lab_banner_path }}"
      register: banner_stat

    - name: Xác nhận banner tồn tại, là file thường và có mode 0644
      ansible.builtin.assert:
        that:
          - banner_stat.stat.exists | default(false)
          - banner_stat.stat.isreg | default(false)
          - banner_stat.stat.mode | default('') == '0644'
        fail_msg: "Banner không tồn tại, sai loại file hoặc sai quyền"
        success_msg: "Banner tồn tại với mode 0644"

    - name: Đọc nội dung banner từ máy đích
      ansible.builtin.slurp:
        src: "{{ lab_banner_path }}"
      register: banner_readback

    - name: Đối chiếu nội dung thật với cấu hình đã khai báo
      ansible.builtin.assert:
        that:
          - (banner_readback.content | b64decode) == (lab_banner_text ~ '\n')
        fail_msg: "Nội dung banner trên host chưa khớp cấu hình mong muốn"
        success_msg: "Nội dung banner khớp cấu hình mong muốn"
```

Khác với task `copy`, playbook `verify.yml` **không ghi file**. Module `stat` xác nhận file và mode thực tế; `slurp` đọc bytes từ host đích dưới dạng base64; `b64decode` chuyển về chuỗi để so sánh nội dung. `assert` thất bại nếu trạng thái không phù hợp với đầu vào đã khai báo.

Vì đây là banner công khai, ví dụ có thể đọc và so sánh chuỗi. Với password, token hay chứng chỉ, **không đưa bí mật vào output/debug**; hãy sử dụng phương pháp kiểm chứng thích hợp và `no_log: true`, đồng thời giới hạn quyền đọc/log/artifact.

**Giới hạn của phép kiểm:** phép so sánh sử dụng cùng `lab_banner_text` mà deploy dùng, nên nó chứng minh **trạng thái máy phù hợp cấu hình khai báo**. Nó không chứng minh bản khai báo đúng với yêu cầu nghiệp vụ độc lập. Để kiểm tra yêu cầu độc lập, thêm một kiểm thử đặc tả hoặc fixture do bên kiểm thử phê duyệt.

### 5.4. Chạy ba lớp kiểm tra theo thứ tự

Tại thư mục `ansible-testing-lab/` trên control node:

**Lớp 1 — Cú pháp**

```bash
ansible-playbook -i inventory.ini deploy.yml --syntax-check
ansible-playbook -i inventory.ini verify.yml --syntax-check
```

**Lớp 2 — Phong cách**

```bash
ansible-lint deploy.yml verify.yml
```

Nếu pipeline yêu cầu kiểm tra YAML riêng:

```bash
yamllint deploy.yml verify.yml group_vars/all.yml
```

Lưu ý `yamllint` có bộ quy tắc mặc định riêng và có thể yêu cầu file cấu hình phù hợp. Không nên suy ra playbook sai hành vi chỉ vì một quy tắc định dạng khác với chuẩn dự án.

**Lớp 3 — Hành vi**

```bash
# Kiểm tra đúng host và có thể kết nối
ansible-playbook -i inventory.ini deploy.yml --list-hosts
ansible -i inventory.ini lab -m ansible.builtin.ping

# Dự báo thay đổi với module có hỗ trợ
ansible-playbook -i inventory.ini deploy.yml --check --diff \
  --limit lab01.example.internal

# Triển khai thật trên host lab
ansible-playbook -i inventory.ini deploy.yml \
  --limit lab01.example.internal

# Đọc lại file thực tế và kiểm chứng kết quả
ansible-playbook -i inventory.ini verify.yml \
  --limit lab01.example.internal

# Chạy deploy lần hai, kỳ vọng task copy không đổi khi đầu vào giữ nguyên
ansible-playbook -i inventory.ini deploy.yml \
  --limit lab01.example.internal
```

Khi kiểm tra thành công:

- `--syntax-check` không báo lỗi cấu trúc.
- `ansible-lint` không còn vi phạm theo cấu hình rule đang áp dụng.
- Lần triển khai thật tạo hoặc cập nhật file trên host lab.
- `verify.yml` trả kết quả pass cho cả metadata lẫn nội dung.
- Lần chạy deploy thứ hai thường có `changed=0` ở task `copy`; `debug` cũng không làm thay đổi host.

**Không có lệnh nào ở trên được coi là đã chạy trong tài liệu này**. Đây là bài thực hành để người học thực thi trong môi trường phù hợp; kết quả còn phụ thuộc quyền, kết nối, Ansible/collection đã cài và trạng thái ban đầu.

### 5.5. Tạo một lỗi hành vi có chủ đích trong lab

Để quan sát vì sao chỉ kiểm tra cú pháp/lint là chưa đủ, sau khi triển khai, sửa **duy nhất file trong lab**:

```bash
# Chạy trên máy LAB, không chạy trên production
printf 'Manual change on lab\n' > /var/tmp/ansible-training-banner.txt
```

Chạy `verify.yml`: nó phải báo lỗi vì nội dung thực tế khác `lab_banner_text`. Cú pháp `deploy.yml` và `verify.yml` vẫn không đổi nên kết quả syntax check và lint cũng không đổi.

Sau đó chạy lại `deploy.yml`, rồi chạy `verify.yml`:

```bash
ansible-playbook -i inventory.ini deploy.yml \
  --limit lab01.example.internal
ansible-playbook -i inventory.ini verify.yml \
  --limit lab01.example.internal
```

Nếu điều kiện môi trường cho phép, lần triển khai sẽ khôi phục file về trạng thái khai báo và phép kiểm nội dung sẽ pass. Đây là một ví dụ nhỏ của **phát hiện sai lệch (drift) và hội tụ cấu hình**.

## 6. Idempotency là đặc tính hành vi, không phải quy tắc cú pháp

Một role hoặc playbook được xem là **idempotent** trong phạm vi quản lý khi chạy lại với cùng đầu vào trên hệ thống đã đạt trạng thái mong muốn **không gây thay đổi không cần thiết**.

Ví dụ hai hướng viết:

**Dễ gây thay đổi ở mỗi lần chạy:**

```yaml
- name: Ghi timestamp mỗi khi chạy
  ansible.builtin.shell: date > /var/tmp/lab-generated-at.txt
```

Lệnh tạo dữ liệu khác nhau ở mỗi lần gọi và module `shell` không thể tự biết liệu trạng thái mong muốn đã đạt hay chưa. Nó cũng có thể bị lint cảnh báo vì sử dụng shell hoặc thiếu cách khai báo trạng thái thay đổi. Cùng một lệnh chạy thành công nhiều lần **không chứng minh idempotency**.

**Thể hiện trạng thái mong muốn:**

```yaml
- name: Đảm bảo banner có nội dung và quyền chuẩn
  ansible.builtin.copy:
    dest: /var/tmp/ansible-training-banner.txt
    content: "Managed by Ansible - lab\n"
    mode: "0644"
```

Với module có khả năng so sánh nội dung, Ansible có thể báo `ok` khi file đã đúng. Nhưng **`changed=0` ở mọi task chưa đủ** để tuyên bố playbook đúng hành vi: có thể task không hề quản lý một yêu cầu quan trọng, bị `when` bỏ qua, hoặc dùng `changed_when: false` để che một thay đổi có thật.

Để test idempotency có ý nghĩa, cần bảo đảm:

1. Lần chạy đầu **thực sự đưa host về trạng thái cần thiết** và được xác minh độc lập.
2. Không có tác nhân ngoài tự đổi trạng thái giữa hai lần chạy.
3. Lần chạy sau dùng **cùng input**, inventory, phiên bản role/collection và điều kiện môi trường.
4. Không có thay đổi bất ngờ trong recap và kết quả quan sát vẫn đúng.

Một số tác vụ được thiết kế cố ý thay đổi (ví dụ luân chuyển token định kỳ); cần mô tả ngoại lệ và điều kiện kỳ vọng rõ ràng, không ép mọi task luôn `changed=0`.

## 7. Kiểm thử role và collection ở quy mô lớn hơn

Với playbook nhỏ, một môi trường lab và file `verify.yml` có thể đủ minh họa. Với **role**, **collection** hoặc nhiều platform, nên tách rõ các lớp test và có dữ liệu kiểm thử tái lập.

### Kiểm thử cấu trúc và hợp đồng đầu vào

- Kiểm tra YAML và khả năng nạp role/collection bằng syntax check.
- Chạy `ansible-lint` trên nội dung liên quan.
- Kiểm tra biến công khai có mặc định hợp lý, không để lộ bí mật; với biến đầu vào quan trọng, dùng `ansible.builtin.assert` để kiểm tra kiểu/giá trị khi chạy.
- Xác nhận version trong `requirements.yml` và runtime tương thích; môi trường CI cần dùng cùng dependencies với staging.

### Kiểm thử hội tụ và hậu điều kiện

Một kịch bản role được triển khai lên môi trường thử phù hợp:

1. **Prepare:** khởi tạo host test, tạo dữ liệu đầu vào, xác định trạng thái ban đầu.
2. **Converge:** gọi role/playbook và đưa tài nguyên về trạng thái mong muốn.
3. **Verify:** kiểm tra file, package, service, port, API, quyền và những điều kiện thực tế được yêu cầu.
4. **Idempotence:** chạy lại, đánh giá việc có thay đổi ngoài dự kiến.
5. **Cleanup:** xóa hoặc hoàn nguyên tài nguyên thử nghiệm theo quy trình môi trường.

**Molecule** là một công cụ phổ biến để tổ chức vòng đời thử nghiệm role/collection. Có thể triển khai với container, VM hoặc môi trường phù hợp theo driver/plugin được cấu hình; không giả định mọi role đều test được đầy đủ trong container. Những role quản lý systemd, kernel, mạng, thiết bị vật lý hoặc dịch vụ phân tán có thể cần VM, thiết bị lab hoặc integration environment gần production hơn.

`ansible-test` phù hợp với quy trình phát triển nội dung Ansible/collection, bao gồm các bài kiểm thử sanity/unit/integration trong cấu trúc dự án tương ứng. Không nên chọn công cụ chỉ vì tên gọi; chọn **loại kiểm tra cần chứng minh** và môi trường có thể quan sát hành vi đó.

### Test ma trận môi trường

Một role cấu hình Linux có thể tương thích Ubuntu và Rocky Linux nhưng dùng package manager, tên service hoặc cấu trúc filesystem khác nhau. Khi đó test nên bao phủ các tổ hợp có rủi ro:

| Trục kiểm tra | Ví dụ | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Hệ điều hành | Ubuntu/Debian, Rocky/RHEL | Khác package, service, SELinux, đường dẫn. |
| Phiên bản Ansible/collection | Các phiên bản được hỗ trợ trong CI | Module đổi argspec hoặc hành vi. |
| Phạm vi inventory | Một host, một nhóm, staging | Lỗi biến theo nhóm, sai host hoặc xung đột. |
| Trạng thái ban đầu | Tài nguyên chưa có, đã đúng, bị sửa thủ công | Chỉ test happy path, không phát hiện drift/khả năng hội tụ. |
| Quyền truy cập | User thông thường, `become` cần thiết | Cú pháp pass nhưng runtime thiếu quyền. |
| Dữ liệu cấu hình | Giá trị mặc định, giá trị ghi đè, secret | Lỗi Jinja2, lỗi Vault hoặc rò rỉ log. |

Không cần chạy vô hạn các tổ hợp. Ưu tiên theo phạm vi hỗ trợ đã công bố, nguy cơ của thay đổi và khả năng tái lập môi trường.

## 8. Áp dụng với Ansible Vault, network devices và deployment

Ba lớp kiểm tra vẫn cần dùng khi nội dung chuyển từ tệp đơn giản sang các nghiệp vụ hạ tầng khác.

### Với secret và Ansible Vault

- **Syntax:** playbook có thể nạp được khi cung cấp Vault ID/mật khẩu cần thiết trong môi trường kiểm tra.
- **Lint:** phát hiện một số mẫu không an toàn trong cách viết task, nhưng không bảo đảm secret không lộ trong mọi code path.
- **Behavior:** thử trên môi trường an toàn với credential được cấp quyền; xác minh secret đến đúng nơi, quyền file chặt, log không chứa bản rõ và đường đổi/thu hồi secret hoạt động.

`--diff` và output `debug` có thể lộ secret sau khi giải mã; dùng `no_log: true` và chỉ lưu artifact kiểm thử đã loại dữ liệu nhạy cảm. Không cho rằng Vault tự che mọi đầu ra runtime.

### Với thiết bị mạng

- **Syntax:** FQCN, tham số và cấu trúc playbook hợp lệ.
- **Lint:** tên task, cấu trúc, quy tắc chung và các cảnh báo được hỗ trợ.
- **Behavior:** dùng resource module `state: rendered` để xem trước lệnh offline; dùng `gathered` để đọc cấu hình, rồi kiểm tra CLI/telemetry vận hành thật sau khi thay đổi.

Không dùng check mode hoặc `rendered` như bằng chứng cổng mạng không bị mất kết nối. Với `overridden`/`deleted`, test trên lab cùng phương án console/OOB trước khi can thiệp thiết bị thật.

### Với triển khai ứng dụng

- **Syntax:** gọi role, module tải artifact, handler và block/rescue đúng cấu trúc.
- **Lint:** kiểm tra tính rõ ràng của task, quyền file, mô hình sử dụng shell và độ ổn định của dependency.
- **Behavior:** kiểm tra artifact checksum, dịch vụ thực sự chạy, endpoint health, nội dung API, bản triển khai thứ hai không thay đổi bất thường; diễn tập rollback và đánh giá tương thích dữ liệu.

Một deployment có thể pass syntax/lint và thậm chí HTTP health `200` nhưng vẫn sai nghiệp vụ nếu phiên bản cũ không đọc được schema sau migration. Kiểm thử hành vi cần bám **hợp đồng dữ liệu và rủi ro thực tế**, không chỉ cờ kết thúc của Ansible.

## 9. Thiết kế cổng CI/CD cho kiểm thử Ansible

Trong pipeline, nên chia các bước có mục đích và điều kiện pass/fail riêng:

```mermaid
flowchart LR
    A["Pull request"] --> B["Cài dependency phiên bản cố định"]
    B --> C["YAML + ansible-playbook --syntax-check"]
    C --> D["ansible-lint"]
    D --> E["Lab / Molecule converge"]
    E --> F["Verify hậu điều kiện"]
    F --> G["Test idempotency"]
    G --> H["Review kết quả & triển khai canary"]
```

Ví dụ các lệnh cho dự án lab:

```bash
# Gate 1: cú pháp
ansible-playbook -i inventory.ini deploy.yml --syntax-check
ansible-playbook -i inventory.ini verify.yml --syntax-check

# Gate 2: quy tắc tĩnh
ansible-lint deploy.yml verify.yml

# Gate 3: chạy thật và kiểm chứng trên tài nguyên lab được cấp quyền
ansible-playbook -i inventory.ini deploy.yml --limit lab01.example.internal
ansible-playbook -i inventory.ini verify.yml --limit lab01.example.internal

# Gate 4: kiểm tra chạy lại cùng input
ansible-playbook -i inventory.ini deploy.yml --limit lab01.example.internal
```

Cần đánh giá **kết quả thay đổi của gate idempotency** bằng dữ liệu có cấu trúc hoặc output kiểm soát được. `ansible-playbook` có thể thoát mã 0 khi `changed > 0`, nên **chỉ kiểm tra exit code bằng 0 không đủ để xác nhận idempotency**. Trong CI thực tế, có thể dùng callback/report phù hợp hoặc công cụ test chuyên dụng để xác nhận số task thay đổi và loại trừ ngoại lệ đã định nghĩa.

Một pipeline hữu ích cần lưu bằng chứng:

| Gate | Điều kiện pass | Bằng chứng |
| --- | --- | --- |
| Cú pháp | Không có lỗi phân tích/nạp nội dung. | Log syntax check, revision được kiểm tra. |
| Phong cách | Không có vi phạm rule bị cấu hình là lỗi. | Báo cáo lint, phiên bản/rule profile. |
| Hội tụ | Deploy thật trên lab hoàn tất, không có host thất bại hoặc mất kết nối. | Recap, danh sách host, log đã lọc secret. |
| Verify | Mọi hậu điều kiện quan trọng đạt. | Kết quả `assert`/API/metadata và tên môi trường. |
| Idempotency | Lượt chạy sau không có thay đổi ngoài ngoại lệ. | Báo cáo `changed` và policy ngoại lệ. |
| Triển khai canary | Health và chỉ số nghiệp vụ đạt trong thời gian theo dõi. | Telemetry, quyết định tiếp tục/rollback. |

**Không chạy gate hành vi trên production chỉ để thay thế staging.** Test làm thay đổi tài nguyên phải dùng môi trường đã cấp quyền và có kế hoạch phục hồi. Khi cần đánh giá production, cân nhắc tác vụ quan sát chỉ đọc, phạm vi `--limit`, maintenance window và phê duyệt vận hành.

## 10. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai? | Cách xử lý |
| --- | --- | --- |
| “`--syntax-check` pass là playbook đúng.” | Chỉ chứng minh lớp cú pháp/nạp nội dung, chưa thực thi. | Chạy lint và kiểm chứng hậu điều kiện trên môi trường phù hợp. |
| “Lint không báo lỗi nghĩa là không có bug.” | Phân tích tĩnh không thấy mọi trạng thái runtime và nghiệp vụ. | Test hành vi, kiểm tra edge case, regression. |
| “`--check --diff` tương đương chạy thật.” | Module có giới hạn check/diff; không chứng minh service/API hoạt động. | Chạy thật trong lab rồi quan sát kết quả. |
| “Exit code 0 chứng minh idempotency.” | Có thể thành công nhưng vẫn `changed>0`. | Kiểm tra số thay đổi và trạng thái thực lần hai. |
| “`changed=0` nghĩa là không có drift.” | Task có thể skip, không quản lý đủ thuộc tính hoặc host unreachable. | Theo dõi phạm vi và thêm các phép kiểm thuộc tính cần thiết. |
| “Cứ thêm `changed_when: false` để hết báo thay đổi.” | Che kết quả thay vì sửa nguyên nhân. | Dùng module khai báo trạng thái hoặc điều kiện `creates`/`removes` thích hợp. |
| “Test pass trên một distro là dùng được mọi môi trường.” | Package, service, permission và dependency khác nhau. | Test ma trận những nền tảng đã cam kết hỗ trợ. |
| “Đã mã hóa Vault thì log test không lộ secret.” | Mật khẩu/bản rõ có thể xuất hiện sau giải mã. | Dùng `no_log`, kiểm soát log và credential. |
| “Molecule bắt buộc phải dùng Docker.” | Driver, platform và backend thử nghiệm phụ thuộc cấu hình. | Chọn môi trường mô phỏng đúng tính năng cần kiểm. |

## 11. Checklist nghiệm thu bài học

- [ ] Phân biệt được kiểm tra **cú pháp**, **phong cách/quy tắc tĩnh** và **hành vi thực tế**.
- [ ] Dùng được `ansible-playbook --syntax-check` và hiểu nó **không chạy task**.
- [ ] Dùng được `ansible-lint`, giải thích được một rule vi phạm mà syntax check vẫn cho qua.
- [ ] Biết rằng `yamllint` kiểm tra YAML chứ không thay thế ngữ nghĩa của Ansible.
- [ ] Có playbook deploy dùng module khai báo trạng thái, biến từ inventory và quyền file xác định.
- [ ] Có test `stat`/`slurp`/`assert` kiểm tra hậu điều kiện độc lập với recap triển khai.
- [ ] Biết dùng `--check --diff` để dự báo thay đổi và nêu được những giới hạn của check mode.
- [ ] Kiểm thử được trạng thái sau deploy và việc chạy lại có idempotent hay không.
- [ ] Có khả năng tạo và phát hiện một sai lệch có chủ đích trên host lab.
- [ ] Hiểu vì sao kiểm thử phải mở rộng theo OS, phiên bản dependency, quyền, inventory và biến.
- [ ] Có kế hoạch bảo vệ secret và không đưa kết quả nhạy cảm vào log kiểm thử.
- [ ] Có cổng CI/CD phân biệt lint pass, verify pass và trạng thái vận hành sau rollout.

Trong thực tế, **kiểm tra cú pháp** giúp phát hiện lỗi cấu trúc sớm; **kiểm tra phong cách** duy trì chất lượng và cảnh báo những mẫu cấu hình dễ gây sự cố; còn **kiểm chứng hành vi** cung cấp bằng chứng rằng hạ tầng đạt trạng thái yêu cầu trên môi trường đã thử. Chỉ khi kết hợp các lớp này với inventory, biến, roles, collections, Vault và quy trình triển khai phù hợp, đội DevOps mới có đủ cơ sở để vận hành Ansible nhất quán trên nhiều máy.

### Tài liệu tham khảo

- [Ansible — ansible-playbook CLI: syntax-check, check, diff và limit](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
- [Ansible — Check mode và diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible Lint — Documentation, rules và profiles](https://ansible.readthedocs.io/projects/lint/)
- [Molecule — Documentation](https://ansible.readthedocs.io/projects/molecule/)
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
- [Ansible — ansible.builtin.stat](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
- [Ansible — ansible.builtin.slurp](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/slurp_module.html)
