# Thay nội dung bị loại bỏ hoặc đổi namespace theo hướng dẫn chính thức trong Ansible

## 1. Vì sao nâng cấp Ansible không chỉ là đổi phiên bản?

Trong một hệ thống tự động hóa cấu hình, Ansible dựa vào **inventory**, connection plugin, playbook, module, role, collection và các biến Jinja2 để quản lý nhiều máy nhất quán. Khi nâng cấp `ansible-core`, gói cộng đồng `ansible`, collection hoặc Execution Environment, một task vốn chạy tốt có thể bắt đầu cảnh báo, không tìm thấy module, đổi cách xử lý dữ liệu hoặc chọn nhầm plugin mang tên giống nhau.

Ví dụ, một playbook cũ dùng action `include` có thể không còn chạy trên Ansible mới; một module về Docker hiện cần FQCN `community.docker.docker_container`, không được suy đoán nó thuộc `ansible.builtin`; hoặc cấu hình `ignore_files` của `include_vars` cần chuyển từ chuỗi thành list. Những trường hợp này không nên sửa bằng cách tắt cảnh báo hay đổi tên theo phỏng đoán.

Bài học thuộc chương **Nâng cấp**, tập trung vào quy trình **đọc hướng dẫn chuyển phiên bản (porting guide) → xác định tác động → thay đúng nội dung/namespace → kiểm thử → triển khai có kiểm soát**. Sau bài này bạn có thể:

- Phân biệt **deprecated**, **removed**, **redirected/renamed** và **behavioral change**.
- Tra đúng tài liệu theo phiên bản `ansible-core`, gói `ansible` và collection.
- Chuyển tên module/plugin sang **Fully Qualified Collection Name (FQCN)** chính thức thay vì dựa vào alias tạm.
- Thay action `include` đã bị loại bỏ bằng `include_tasks`, `import_tasks`, `import_playbook` hoặc cơ chế role phù hợp **mà vẫn giữ ý nghĩa động/tĩnh**.
- Nâng cấp tham số, kiểu dữ liệu và facts theo porting guide, không chỉ sửa tên module.
- Ghim dependency và Execution Environment để mã chạy trong CI/AWX giống môi trường thử nghiệm.
- Chứng minh thay đổi bằng syntax/lint, kiểm tra host scope, check mode, Molecule/integration test và canary.
- Có phương án rollback khi phiên bản mới làm hỏng quy trình vận hành.

> **Quy tắc:** Một thông báo deprecation là chỉ dẫn để xác minh **tác nhân, phiên bản, lựa chọn thay thế và thời điểm loại bỏ**, không phải lệnh để thay mọi chuỗi giống nhau trong repository. Nội dung chính thức thay đổi theo release; luôn đối chiếu porting guide và trang module của **version thực tế sẽ triển khai**.

## 2. Bốn trạng thái vòng đời thường bị nhầm lẫn

| Trạng thái | Ý nghĩa | Hiện tượng | Hướng xử lý |
| --- | --- | --- | --- |
| **Deprecated** | Tính năng vẫn có thể chạy nhưng bị đánh dấu sẽ thay đổi hoặc bị loại bỏ. | `[DEPRECATION WARNING]`, tài liệu có mục Deprecated. | Đọc replacement, migration deadline và đổi có kiểm thử trước khi bị gỡ. |
| **Removed / tombstoned** | Nội dung không còn khả dụng ở phiên bản hiện tại; tombstone có thể trả thông báo giải thích. | Module/action không tồn tại hoặc thông báo chỉ rõ replacement. | Dùng nội dung thay thế; không mong alias tiếp tục chạy. |
| **Redirect / alias** | Tên cũ được điều hướng đến plugin/module tên mới, có thể qua `meta/runtime.yml` của collection. | Lệnh cũ có thể vẫn chạy; docs/lint ưu tiên tên chuẩn. | Dùng **canonical FQCN** trước khi redirect hết hiệu lực, kiểm tra collection đích. |
| **Behavior/parameter change** | Tên plugin vẫn có nhưng tham số, output, kiểu dữ liệu hoặc hành vi khác. | Task fail schema/conditional, hoặc job chạy nhưng thay đổi ngoài dự kiến. | Đọc porting guide và module docs, sửa cấu trúc đầu vào và hậu điều kiện. |

**Không đồng nhất “đổi namespace” với “được chuyển logic nguyên vẹn”.** Một module có thể được di chuyển sang collection khác và tồn tại redirect; ngược lại module cũ bị deprecate rồi thay bằng module mới với **schema khác**. Chỉ đổi tiền tố tên mà không kiểm tra parameters có thể tạo lỗi hoặc thao tác khác dự kiến.

Hướng dẫn vòng đời của Ansible mô tả deprecation, redirect và tombstone trong metadata `meta/runtime.yml`; redirect có thể trỏ sang một FQCN ở collection khác. Đó là **cơ chế chuyển tiếp**, không phải hợp đồng rằng tên cũ tồn tại mãi.

```mermaid
flowchart LR
    A["Tên module/plugin cũ"] --> B{"Kiểm tra docs & porting guide"}
    B -->|"Deprecated"| C["Lập kế hoạch đổi trước deadline"]
    B -->|"Redirect"| D["Chuyển sang canonical FQCN"]
    B -->|"Removed"| E["Thay bằng module/action được đề xuất"]
    B -->|"Behavior change"| F["Sửa tham số/logic và test"]
    C --> G["Pin dependency + test"]
    D --> G
    E --> G
    F --> G
    G --> H["Canary rồi rollout"]
```

## 3. Xác định ba phiên bản khác nhau trước khi sửa mã

Trong Ansible hiện đại, phải phân biệt:

1. **`ansible-core`**: engine, cú pháp playbook, module/plugin `ansible.builtin` và cơ chế thực thi.
2. **Gói cộng đồng `ansible`**: bản phân phối gồm `ansible-core` cùng một tập collection cộng đồng. Version của gói này **không đồng nhất** với version `ansible-core`.
3. **Collection riêng**: `amazon.aws`, `community.docker`, `kubernetes.core`, `ansible.windows`, `ansible.posix`, v.v. Mỗi collection có lifecycle, dependency và version riêng.

Ví dụ `ansible-core 2.20` thuộc một nhánh engine cụ thể, trong khi `amazon.aws 12.x` là bản của một collection; không thể suy ra cả hai dùng chung số phiên bản. Tương tự, version của Python trên controller và managed host còn có phạm vi hỗ trợ riêng.

Trên **đúng controller/Execution Environment sẽ chạy job**:

```bash
ansible --version

# Đọc collection và các phiên bản hiện có.
ansible-galaxy collection list

# Tra FQCN/requirements của module hiện tại.
ansible-doc -t module ansible.builtin.include_tasks
ansible-doc -t module community.docker.docker_container

# Xác định cấu hình Ansible nào thực sự được nạp.
ansible-config dump --only-changed
```

Các lệnh trên chỉ đọc cấu hình và metadata. Khi chạy trong AWX/Automation Controller, kết quả từ laptop cá nhân không nhất thiết bằng môi trường job: hãy xác định **Execution Environment image digest**, `ansible-core` và collections được cài trong image thực tế.

Nếu tổ chức dùng virtualenv, pipx, container hoặc `ansible-navigator`, phải chạy công cụ kiểm chứng **trong đúng môi trường Python/runtime**, tránh sửa playbook dựa trên tài liệu của một phiên bản khác.

## 4. Đọc porting guide và module documentation theo thứ tự nào?

**Nguồn ưu tiên** khi thấy cảnh báo:

1. **Thông báo lỗi/deprecation từ runtime**: ghi lại tên module/plugin và đường dẫn task, phiên bản đang chạy, lời khuyên replacement và ngày/version removal nếu có.
2. **Porting guide của `ansible-core`** cho từng version từ bản hiện tại đến bản mục tiêu: engine, templating, module builtin, Python support, behavior.
3. **Porting guide của gói `ansible`** và changelog **từng collection** trong tập dependency thực tế: module chuyển namespace, tham số thay đổi, phiên bản tối thiểu.
4. **Trang tài liệu FQCN đích** ở bản collection được pin: `Requirements`, `Parameters`, `Return Values`, `Examples`, deprecations và redirects.
5. **`ansible-doc`/`ansible-lint` trong môi trường mục tiêu**: xác minh FQCN mới tồn tại và task theo chuẩn, sau đó test thực tế.

Một thay đổi qua nhiều bản cần đọc **tất cả các bước trung gian**. Ví dụ nâng từ engine rất cũ lên `ansible-core 2.20` không chỉ cần porting guide 2.20: việc gỡ `include` ở 2.16 và thay đổi Jinja ở 2.19 cũng có thể gây lỗi.

Tài liệu porting guides chính thức:

- [Ansible Core Porting Guides](https://docs.ansible.com/projects/ansible/latest/porting_guides/core_porting_guides.html) — chọn từng bản engine.
- [Ansible Community Porting Guides](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guides.html) — gói Ansible và collections.
- [Ansible Module/Plugin Lifecycle](https://docs.ansible.com/projects/ansible/latest/dev_guide/module_lifecycle.html) — trạng thái deprecation, redirect, tombstone.

**Tránh chỉ đọc trang “latest”** nếu dự án đang chạy collection cũ. Một FQCN có mặt trên docs latest nhưng không tồn tại ở version được pin trong EE; tương tự tham số mới có thể chưa được hỗ trợ trong môi trường hiện tại.

## 5. Chẩn đoán thông báo deprecation có phương pháp

Một số cảnh báo xuất hiện khi parse playbook, một số khi plugin thực thi hoặc khi đọc trường trong task result. Cần lưu chính xác **ngữ cảnh đầu tiên** mà warning xuất hiện.

| Dạng thông báo | Câu hỏi nên hỏi | Hành động |
| --- | --- | --- |
| `[DEPRECATION WARNING] ... use X instead` | X là FQCN nào? Từ version nào? Thay đổi args không? | Mở docs của X, viết before/after và test. |
| `couldn't resolve module/action` | Module đã bị remove hay collection đích chưa được cài? | Kiểm tra `ansible-doc`, collection list, EE paths và porting guide. |
| `redirecting (type: modules) ...` | Tên nào là canonical, redirect còn sống đến bao giờ? | Chuyển sang FQCN canonical, pin collection mới. |
| `unsupported parameters ...` | Một option bị đổi tên, bỏ hoặc sai kiểu? | So schema cũ/mới và sửa dữ liệu, không bỏ thông số bừa. |
| `conditional expressions must be strings/boolean` | Có thay đổi templating/kiểu ở engine? | Sửa Jinja expression theo porting guide, không ẩn warning. |
| `No module named ...` hoặc import lỗi | Dependency Python/system bị thay version hoặc interpreter khác? | Kiểm tra `Requirements` của module và vị trí thực thi. |
| Task báo `ok` nhưng ứng dụng lỗi | Behavioral change/return value khác? | Test hậu điều kiện, diff cấu hình và health check. |

**Đừng tắt `deprecation_warnings` để có “log sạch”.** Việc ẩn cảnh báo không làm nội dung cũ trở nên được hỗ trợ. Nếu cần giảm ồn, hãy ghi ticket ưu tiên và xác định chính xác tiến độ xử lý từng warning, không thêm `ignore_errors` hoặc bỏ qua schema validation.

## 6. FQCN: dùng đúng namespace, không chỉ đổi tên cho đẹp

Một **Fully Qualified Collection Name** có dạng:

```text
namespace.collection.plugin_name
```

Ví dụ:

| Nội dung | FQCN canonical minh họa | Nguồn |
| --- | --- | --- |
| Copy file cơ bản | `ansible.builtin.copy` | `ansible-core` |
| Include task động | `ansible.builtin.include_tasks` | `ansible-core` |
| Dịch vụ Windows | `ansible.windows.win_service` | Collection `ansible.windows` |
| Docker container | `community.docker.docker_container` | Collection `community.docker` |
| Kubernetes object | `kubernetes.core.k8s` | Collection `kubernetes.core` |
| EC2 instance | `amazon.aws.ec2_instance` | Collection `amazon.aws` |
| Firewalld | `ansible.posix.firewalld` | Collection `ansible.posix` |

Các dòng trên nêu **FQCN hiện hành**. Chúng không khẳng định mỗi plugin từng tồn tại dưới tên `ansible.builtin.<name>` hoặc mọi chuyển đổi là đổi tên 1:1.

Viết thay thế rõ trong playbook:

```yaml
---
- name: Cấu hình máy Linux đã được phê duyệt
  hosts: webservers
  gather_facts: false

  tasks:
    - name: Tạo thư mục cấu hình
      ansible.builtin.file:
        path: /etc/my-app
        state: directory
        mode: "0755"

    - name: Sao chép tệp cấu hình
      ansible.builtin.copy:
        src: files/app.conf
        dest: /etc/my-app/app.conf
        mode: "0644"
```

Dùng FQCN giúp tránh tình huống hai collection đều có module tên `copy` hoặc `file` và một thay đổi `collections:`/collection path khiến task chọn plugin khác. Quy tắc [`fqcn` của ansible-lint](https://docs.ansible.com/projects/lint/rules/fqcn/) cũng khuyến nghị dùng **canonical names** thay vì alias/redirect lâu đời.

**Không cần thêm `collections: [ansible.builtin]` chỉ để module core được nhận ra.** Khi chuyển nội dung, có thể chuẩn hóa FQCN trực tiếp cho từng task/lookup/filter/connection plugin để ý nghĩa rõ ràng.

### 6.1. Redirect không làm collection đích tự xuất hiện

Giả sử plugin cũ `old_space.old_collection.some_module` có redirect tới `new_space.new_collection.some_module`. Nếu collection mới chưa được cài trong EE, dùng tên cũ vẫn có thể lỗi. Khi migrate cần:

- Xác nhận redirect được docs hoặc metadata/changelog của **collection thực tế** ghi nhận.
- Cài và pin **collection đích** phù hợp với engine.
- Sửa FQCN trong playbook/role; cả `lookup`, `filter`, `connection` và inventory plugin khi liên quan.
- Kiểm tra `ansible-doc -t <plugin-type>` có tìm thấy tên mới trong runtime đang chạy không.
- Bỏ dependency collection cũ **chỉ khi** toàn bộ import/redirect/role khác không còn cần nó.

Không tự viết redirect `meta/runtime.yml` trong collection upstream mà bạn không sở hữu. Nếu bạn phát triển **collection nội bộ** và cần hỗ trợ tên cũ, có thể định nghĩa redirect/tombstone trong metadata của chính collection đó theo hướng dẫn cho maintainer và quy trình release riêng.

## 7. Trường hợp xác thực: action `include` đã bị loại bỏ

Theo [Ansible 9 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_9.html), action `include` (cũ) đã bị loại bỏ; tài liệu `ansible.builtin.include` nêu mốc removal ở **`ansible-core 2.16`**. Các lựa chọn thay thế **không tương đương hoàn toàn**:

| Mục tiêu ban đầu | Cách thay phù hợp | Lưu ý quan trọng |
| --- | --- | --- |
| Chèn danh sách task **động** theo biến/`when`/loop | `ansible.builtin.include_tasks` | Nội dung được nạp lúc chạy; khác cách kế thừa tags/when với static import. |
| Chèn danh sách task **tĩnh** biết trước | `ansible.builtin.import_tasks` | Parse trước, `when` được áp cho từng task và có thể đánh giá lại. |
| Chèn **một playbook** từ cấp playbook | `ansible.builtin.import_playbook` | Dùng ở mức playbook, **không** đặt trong `tasks:`. |
| Dùng role **động** | `ansible.builtin.include_role` | Quyết định nạp role lúc chạy. |
| Dùng role **tĩnh** | `ansible.builtin.import_role` | Parse role trước; semantics về condition/tags khác dạng include. |

**Mẫu cũ cần thay:**

```yaml
---
- name: Chạy task bảo trì
  hosts: lab
  tasks:
    - include: maintenance.yml
```

**Mẫu mới nếu cần include động:**

```yaml
---
- name: Chạy task bảo trì
  hosts: lab
  tasks:
    - name: Nạp các task bảo trì tại runtime
      ansible.builtin.include_tasks:
        file: maintenance.yml
      when: maintenance_approved | default(false) | bool
```

**Mẫu mới nếu cần import tĩnh:**

```yaml
---
- name: Chạy task bảo trì
  hosts: lab
  tasks:
    - name: Import task bảo trì được xác định trước
      ansible.builtin.import_tasks: maintenance.yml
```

**Mẫu import playbook ở cấp cao nhất:**

```yaml
---
- ansible.builtin.import_playbook: bootstrap.yml

- ansible.builtin.import_playbook: configure.yml
```

Trong ví dụ `import_playbook`, import-playbook là action cấp playbook; không lồng `ansible.builtin.import_playbook` vào `tasks:` hoặc xem nó như một module chạy trên host. Các play được khai báo trong file nhập phải có `hosts:` và các tham số play phù hợp.

### 7.1. Nguy cơ logic khi thay `include` tự động

Đây là chỗ dễ gây lỗi vận hành:

- `import_tasks` tĩnh và `include_tasks` động có **semantics của `when` khác nhau**. Một task đầu trong file import có thể thay giá trị biến, khiến task tiếp theo bị skip khi `when` được đánh giá lại.
- Với dynamic include, để áp keyword cho các task bên trong cần kiểm tra `apply` của `include_tasks` hoặc bọc `block` phù hợp; tags/`become` không phải luôn truyền xuống theo cách bạn nghĩ.
- `include_tasks` có thể dùng `loop` để include nhiều lần với input khác nhau. Static import không cung cấp cùng cơ chế loop động.
- `--list-tasks`/`--start-at-task` có thể hiển thị và xử lý static/dynamic tasks khác nhau.
- Khi chuyển sang `import_playbook`, phải xét host selection, vars, tags và thứ tự play, không chỉ file path.

**Không thực hiện “find/replace `include:` thành `import_tasks:`” trên toàn repository.** Hãy phân loại từng chỗ dùng theo bản chất task, role hay playbook, rồi chạy test cho tất cả nhánh điều kiện và tags.

## 8. Chuyển module sang collection đích: xác nhận FQCN và schema

Một playbook cũ có thể dùng tên ngắn vì khi đó plugin còn nằm trong một bộ phân phối rộng hơn, hoặc do `collections:` tự động phân giải tên. Khi collection tách ra, cách bền vững là **tra module mới theo documentation rồi viết canonical FQCN**.

### 8.1. Docker: dùng `community.docker.docker_container`

Mẫu không chỉ rõ nguồn collection:

```yaml
---
- name: Container lab theo cách gọi tên ngắn
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Tạo container demo
      docker_container:
        name: demo
        image: nginx:stable-alpine
        state: started
```

Nếu phiên bản cũ nhờ redirect hoặc `collections:` mà tìm được `docker_container`, mẫu này vẫn có thể chạy; **không được suy ra** module thuộc `ansible.builtin`.

Mẫu FQCN rõ ràng cho collection đích:

```yaml
---
- name: Container lab với FQCN đã kiểm tra
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Tạo container demo
      community.docker.docker_container:
        name: demo
        image: nginx:stable-alpine
        state: started
```

Yêu cầu: collection `community.docker` ở version tương thích và Docker daemon/API có thể truy cập từ controller. Task có thể pull image và tạo container khi chạy thật; chỉ dùng trên lab được phép. Image tag mẫu thích hợp cho bài học, còn production nên pin digest/version được phê duyệt.

Tra docs đúng module:

```bash
ansible-galaxy collection list community.docker
ansible-doc -t module community.docker.docker_container
```

### 8.2. Kubernetes: `kubernetes.core.k8s`

Một job quản lý Kubernetes không nên dựa vào `k8s` tên ngắn khi collection namespace có thể khác:

```yaml
- name: Đảm bảo namespace thử nghiệm tồn tại
  kubernetes.core.k8s:
    state: present
    definition:
      apiVersion: v1
      kind: Namespace
      metadata:
        name: ansible-upgrade-lab
```

Khi migrate, phải kiểm tra collection `kubernetes.core`, Python Kubernetes client và `kubeconfig`/RBAC trên host chạy module. Đặt FQCN không tự tạo quyền Kubernetes hoặc cài SDK.

### 8.3. EC2: module mới có thể đổi cả schema

Theo **Ansible 5 Porting Guide**, module AWS `ec2` cũ dựa trên boto đã bị deprecate để chuyển sang module dựa trên boto3 `ec2_instance` và được lên lịch loại bỏ trong release collection tiếp theo. Đây là **trường hợp thay thế hành vi/API**, không chỉ đổi chuỗi `ec2:` thành `amazon.aws.ec2_instance:`.

Một task mới có thể cần:

```yaml
- name: Bảo đảm VM lab đã có và được khởi động
  amazon.aws.ec2_instance:
    name: ansible-upgrade-lab
    region: ap-southeast-1
    image_id: "{{ approved_ami_id }}"
    instance_type: "{{ approved_instance_type }}"
    vpc_subnet_id: "{{ approved_subnet_id }}"
    security_group: "{{ approved_security_group_id }}"
    state: started
    wait: true
    tags:
      Environment: lab
      ManagedBy: ansible
```

Đây chỉ là **đoạn minh họa cú pháp**, chưa có credentials, network/key/user và các biến bắt buộc để chạy. Một task EC2 thật có thể phát sinh chi phí. Để di chuyển từ module cũ, cần đọc schema của `amazon.aws.ec2_instance`, xác định cách chọn resource hiện hữu và idempotency, tham số network, tags, tên instance và trường output.

Không lấy nguyên tham số `instance_tags`, `exact_count` hay output fields của module cũ áp vào module mới mà không kiểm tra: nhiều trường có thiết kế khác. Việc tạo trùng VM trong quá trình “chữa lỗi module” là rủi ro thực tế.

### 8.4. Windows và các plugin khác

Một số module Windows nằm trong collection `ansible.windows` hoặc `community.windows`; module Linux cơ bản nằm trong `ansible.builtin`; các module firewall/SELinux liên quan `ansible.posix`. Hãy dùng trang FQCN cụ thể, ví dụ `ansible.windows.win_service` để quản lý Windows Service. Không được tự đổi `ansible.builtin.service` thành `ansible.windows.win_service` mà vẫn giữ nguyên tham số và kỳ vọng behavior Linux.

**Bài học:** một cuộc migration có thể đồng thời yêu cầu **thay FQCN, cài collection đích, cài SDK, thay parameters và sửa điều kiện kiểm thử**.

## 9. Đổi tham số và kiểu dữ liệu: `include_vars.ignore_files`

Porting Guide cho `ansible-core 2.20` nêu `ansible.builtin.include_vars` cần `ignore_files` là **list**, thay vì chuỗi như một số playbook cũ; tài liệu cũng ghi nhận `extensions` cần đúng kiểu list.

**Mẫu cũ:**

```yaml
- name: Nạp các file biến trong thư mục
  ansible.builtin.include_vars:
    dir: vars/
    ignore_files: ".gitkeep"
```

**Mẫu mới:**

```yaml
- name: Nạp các file biến hợp lệ
  ansible.builtin.include_vars:
    dir: vars/
    ignore_files:
      - ".gitkeep"
    extensions:
      - yml
      - yaml
```

Lưu ý:

- Đường dẫn `vars/` phải tồn tại theo ngữ cảnh playbook/role.
- `ignore_files` liệt kê **tên file** bỏ qua; không phải một biểu thức tùy ý để bỏ mọi file có extension lạ.
- Với `extensions`, dùng list không phải chuỗi `"yml"`. Kiểm tra plugin docs của version hiện chạy nếu có nghi vấn về kiểu.
- Sau khi thay, thử tải inventory/vars trên lab và kiểm tra các giá trị expected. Một lỗi sai kiểu có thể dẫn tới không nạp một file biến production, gây hậu quả gián tiếp.

**Không “sửa” bằng cách tắt validation** hoặc chuyển mọi option thành string. Việc port một tham số phải giữ ý nghĩa của dữ liệu, không chỉ làm warning biến mất.

## 10. Nâng cấp facts: tránh phụ thuộc biến được inject vào namespace chung

Ở một số phiên bản Ansible, facts được truy cập theo hai cách:

- Biến top-level truyền thống như `ansible_distribution`.
- Dictionary `ansible_facts['distribution']`.

Theo [Ansible-core 2.20 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_core_2.20.html), việc inject facts ra biến top-level được đánh dấu deprecated; tài liệu tại thời điểm đó cho biết mặc định `INJECT_FACTS_AS_VARS` dự kiến đổi thành false trong một release tương lai. **Không dựa vào mặc định này để viết role mới.**

**Cách cũ dựa vào injected fact:**

```yaml
- name: In hệ điều hành theo fact top-level
  ansible.builtin.debug:
    msg: "Distribution={{ ansible_distribution }}"
```

**Cách được khuyến nghị:**

```yaml
- name: In hệ điều hành từ dictionary facts
  ansible.builtin.debug:
    msg: "Distribution={{ ansible_facts['distribution'] }}"
```

Điều kiện OS cũng nên dùng:

```yaml
- name: Chỉ chạy khi thuộc Debian family
  ansible.builtin.debug:
    msg: "Đã nhận diện Debian family."
  when: ansible_facts['os_family'] == 'Debian'
```

**Điều kiện:** play phải có `gather_facts: true` hoặc trước đó đã chạy `ansible.builtin.setup` (hoặc có fact cache hợp lệ). Nếu facts chưa được thu thập, chuyển từ `ansible_distribution` sang `ansible_facts['distribution']` **không** tự giải quyết lỗi undefined.

Không cấu hình `inject_facts_as_vars = True` làm giải pháp lâu dài chỉ để giữ nguyên playbook cũ. Có thể cần compatibility window ngắn hạn khi rollback engine, nhưng kế hoạch migration nên chuyển về dictionary chuẩn và test trên các nhóm OS được hỗ trợ.

## 11. Nâng cấp Jinja2 và conditional: thay logic không chỉ đổi tên module

**Ansible-core 2.19** có thay đổi đáng kể ở templating: sử dụng cơ chế native type, theo dõi nguồn dữ liệu và phát hiện nhiều biểu thức conditional không trả boolean hoặc được dựng động không an toàn. Porting guide của 2.19 nhấn mạnh phải kiểm tra role/playbook trong staging vì một số behavior trước đây được chấp nhận nhưng nay báo lỗi.

### 11.1. Không bọc `{{ }}` bên trong `when` hoặc `assert.that`

Mẫu dễ lỗi:

```yaml
- name: Điều kiện theo biến có dư template delimiters
  ansible.builtin.debug:
    msg: "Được bật"
  when: "{{ feature_enabled }}"
```

Mẫu nên dùng:

```yaml
- name: Điều kiện đúng kiểu boolean
  ansible.builtin.debug:
    msg: "Được bật"
  when: feature_enabled | default(false) | bool
```

`when` là một expression, không phải nội dung file Jinja cần render nhiều lần. Đây là cơ chế đáng chú ý khi nâng `ansible-core` lên 2.19+: mã trước đây vô tình dùng **multi-pass templating** có thể bị từ chối.

### 11.2. Đầu vào phải tạo boolean thật

Một expression trong `when` trả dictionary/string không nên được coi là phép kiểm tra thành công chỉ vì object không rỗng:

```yaml
# Không rõ ý nghĩa khi result.data là dictionary:
- name: Mẫu dễ lỗi conditional
  ansible.builtin.debug:
    msg: "Dữ liệu tồn tại"
  when: result.data
```

Thay bằng điều kiện có ý nghĩa và kiểu boolean:

```yaml
- name: Kiểm tra response có dữ liệu mong đợi
  ansible.builtin.debug:
    msg: "Đã có dữ liệu"
  when:
    - result is defined
    - result.data is defined
    - result.data is mapping
    - (result.data | length) > 0
```

Không đặt `ALLOW_BROKEN_CONDITIONALS` để làm “pass” trên production. Đó chỉ là một compatibility escape hatch được tài liệu 2.19 nhắc đến trong quá trình migration; cần sửa biểu thức sai.

### 11.3. Khi cần danh sách, chuyển kiểu rõ

Một biểu thức Jinja `range()` từng được chuyển kiểu ngầm ở một số ngữ cảnh; porting guide 2.19 đưa ví dụ dùng `| list`:

```yaml
- name: In ba phần tử theo loop
  ansible.builtin.debug:
    msg: "index={{ item }}"
  loop: "{{ range(0, 3) | list }}"
```

Không đổi sang `| string` chỉ để ép hết lỗi nếu mục đích thực sự là duyệt list. Hãy xem đầu ra của task/filter, loại dữ liệu được role mong đợi và khả năng tương thích với dữ liệu từ survey/CI.

### 11.4. Không dùng kết quả task làm Jinja expression động

Mẫu dựng expression từ chuỗi tùy ý rồi đánh giá lại là rủi ro bảo mật và không bền vững. Thay vì nhận một operator `"=="` rồi ghép thành code trong `when`, hãy dùng điều kiện tường minh với whitelist dữ liệu:

```yaml
- name: Chỉ cho phép môi trường staging hoặc lab
  ansible.builtin.assert:
    that:
      - target_environment in ['staging', 'lab']
    fail_msg: "Môi trường không được phép."
```

Khi thay behavior templating, phải test cả đường **pass**, **fail** và **skipped**, vì một điều kiện sai có thể không phát cảnh báo nhưng vẫn làm task chạy trên host không mong muốn.

## 12. Module đổi tên hoặc behavior: đọc `Return Values` và validate đầu ra

Một migration đáng tin cậy không dừng ở `ansible-doc new_fqcn`. Nếu module mới có schema/return values khác, task downstream truy cập `register` có thể bị lỗi hoặc nhận dữ liệu sai.

Ví dụ mô hình tổng quát:

```yaml
- name: Lấy thông tin tài nguyên từ module mới
  some_namespace.some_collection.some_module:
    name: example
  register: resource_result

- name: Kiểm tra cấu trúc output bắt buộc trước khi dùng
  ansible.builtin.assert:
    that:
      - resource_result is defined
      - resource_result['resource'] is defined
```

Khối trên là **pseudocode diễn giải**, không phải module có thể chạy. Trước khi viết code thật phải mở `Return Values` của FQCN đích và dùng field đúng. Không nên đổi kết quả bằng `default({})` để những task sau tiếp tục im lặng nếu cấu trúc output không phù hợp.

Các điểm thường thay đổi khi một module/plugin được thay:

| Khía cạnh | Phương pháp so sánh |
| --- | --- |
| Tham số đầu vào | Tên, kiểu, giá trị mặc định, mandatory/mutually exclusive, alias/deprecation. |
| `state` semantics | `present`, `started`, `latest`, `absent` có cùng ý nghĩa không? |
| Idempotency | Task mới có tạo thêm resource hoặc thay đổi nhiều lần không? |
| `register`/return fields | Đối chiếu `Return Values`, nhất là cấu trúc dictionary/list và tên trường. |
| Check/diff mode | Module mới có hỗ trợ `--check --diff` hoặc báo prediction khác? |
| Connection/delegation | Module chạy trên target hay controller, có cần `delegate_to: localhost` không? |
| Dependencies | Python packages, SDK/API versions, privileges và managed OS support. |
| Error handling | `failed_when`, `changed_when`, retry/`until` có còn phù hợp không? |
| Security | Có tăng quyền, tắt TLS, sử dụng secret hoặc mở rộng inventory scope không? |

Đối với module đã bị gỡ hẳn, **tombstone** đôi khi giúp hiển thị lý do và alternative, nhưng không nên phụ thuộc nó như một implementation. Tra docs của module thay thế, không viết code bắt exception để gọi lại tên cũ.

## 13. Không bỏ sót filter, lookup, inventory và connection plugin

Migrations không chỉ xảy ra ở phần tên module ngay sau `tasks:`. Một role có thể sử dụng:

- `lookup('ansible.builtin.env', 'KEY')` hoặc lookup plugin khác trong Jinja.
- Filter `namespace.collection.filter_name`, ví dụ filter phụ thuộc collection.
- Inventory plugin trong file `*.aws_ec2.yml` hoặc plugin của cloud/vendor khác.
- Connection plugin trong `ansible_connection`, ví dụ `ansible.builtin.ssh`, `ansible.builtin.psrp`.
- Callback plugin, vars plugin, strategy plugin trong `ansible.cfg`.
- `import_role`/`include_role` mang tên role FQCN.

Các loại plugin có bảng docs riêng:

```bash
ansible-doc -t inventory amazon.aws.aws_ec2
ansible-doc -t connection ansible.builtin.ssh
ansible-doc -t lookup ansible.builtin.env
ansible-doc -t module ansible.builtin.import_role
```

Một tên callback/lookup bị loại bỏ có thể không xuất hiện trong `ansible-playbook --syntax-check` của file chính nếu chỉ được gọi ở runtime hoặc qua job template. Tương tự một inventory plugin chưa được load có thể làm `ansible-inventory` không có host dù playbook syntactically hợp lệ.

**FQCN cần được thay tại nơi sử dụng.** Với inventory plugin, key `plugin:` phải trỏ đúng tên hiện được tài liệu hỗ trợ; với connection plugin, `ansible_connection` phải khớp plugin và biến cấu hình riêng. Đừng thay module và bỏ quên dependency lookup/filter nằm bên trong role hoặc template.

## 14. Chuẩn hóa `requirements.yml` và Execution Environment sau migration

Nếu playbook đã đổi FQCN đích nhưng runtime chưa cài collection, task vẫn lỗi. Cần cập nhật **dependency manifest**, **runtime image** và **tài liệu triển khai** trong cùng thay đổi.

Ví dụ `collections/requirements.yml` dành cho project lab:

```yaml
---
collections:
  - name: community.docker
    version: "==5.4.0"
  - name: kubernetes.core
    version: "==6.0.0"
  - name: amazon.aws
    version: "==12.0.0"
```

Đây là **ví dụ cú pháp ghim version**, không phải một tập version được bảo đảm tương thích lẫn nhau với mọi `ansible-core` hoặc cloud SDK. Khi chạy thực, phải đối chiếu release note/requirements của từng collection, chọn một tập đã kiểm thử và có trong nguồn phân phối được duyệt.

Cài collection trong môi trường lab/CI:

```bash
ansible-galaxy collection install -r collections/requirements.yml

# Kiểm tra chính runtime đang dùng.
ansible-galaxy collection list
ansible-doc -t module community.docker.docker_container
```

Đối với AWX/Automation Controller, execution environment đóng gói Ansible, collections và nhiều thư viện Python/system. Sau migration cần rebuild EE từ base image được duyệt, chạy kiểm thử trong image mới, ghi lại **image digest** và cập nhật job template có kiểm soát. Chỉ cập nhật `requirements.yml` trong Git **không tự đổi** collections đã đóng gói trong EE hiện được job sử dụng.

Không thay toàn bộ dependencies lên `latest` một lần để chữa một redirect. Nên nâng lần lượt version engine, collection và EE theo ma trận tương thích, ghi lại lock/version và kết quả test, giảm phạm vi khi rollback.

### 14.1. Gỡ collection cũ lúc nào?

Không xóa một collection khỏi EE chỉ vì bạn sửa xong một module:

1. Tìm các reference còn lại trong playbooks, roles, inventory và plugin config.
2. Kiểm tra collection khác có dùng nó làm dependency hoặc redirect source không.
3. Kiểm tra `ansible-doc` của các FQCN còn sử dụng trên image mới.
4. Chạy lại full role integration tests và inventory dynamic discovery.
5. Chỉ sau đó xóa dependency không dùng, rồi build EE mới và canary.

Nếu redirect được cung cấp bởi collection cũ, việc gỡ collection đó **trước** khi sửa mọi callsite có thể làm thay đổi đang chạy mất hoàn toàn khả năng resolve module.

## 15. Khoanh vùng tác động trước khi sửa hàng loạt

Để nâng cấp an toàn, cần lập danh sách **những callsite thật sự bị ảnh hưởng**, bao gồm playbook chính, role dùng chung, template Jinja, inventory plugin, execution environment và job template.

Một vòng khảo sát chỉ đọc trên project được phép có thể dùng:

```bash
# Xác định tool và phiên bản trong môi trường build/test.
ansible --version
ansible-galaxy collection list
ansible-config dump --only-changed

# Tìm action include cũ hoặc một số tên module ngắn trong file YAML.
# Cần cài ripgrep (rg); đây chỉ là tìm chuỗi, chưa phải phân tích AST.
rg -n '^[[:space:]]*-[[:space:]]*(include|docker_container|ec2):' \
  playbooks roles

# Tìm tên ngắn hoặc tham chiếu còn lại, kể cả khi không có "- ".
rg -n 'include:|docker_container:|ansible_distribution|ignore_files:' \
  playbooks roles inventories
```

Các lệnh trên **chỉ mang tính gợi ý**: chúng có thể bỏ sót cấu hình trong một file khác, role được lấy từ Galaxy, dynamic include, filter Jinja, `ansible.cfg` hoặc các string được tạo động. Chúng cũng có thể báo trúng chuỗi nằm trong comment/tài liệu. Đừng thay tất cả kết quả của `rg` bằng regex tự động.

Lập một bảng làm việc:

| ID | Vị trí | Hiện trạng | Thông tin phiên bản | Đích theo docs | Rủi ro và test |
| --- | --- | --- | --- | --- | --- |
| MIG-01 | `roles/base/tasks/main.yml` | `include: setup.yml` | Removed core 2.16 | `include_tasks` hoặc `import_tasks` tùy semantics | Kiểm tra when/tags/loop. |
| MIG-02 | `roles/app/tasks/vars.yml` | `ignore_files: ".gitkeep"` | Core 2.20 yêu cầu list | `ignore_files: [".gitkeep"]` | Kiểm tra biến thực tế được load. |
| MIG-03 | `roles/app/tasks/main.yml` | `ansible_distribution` | Injected fact deprecated | `ansible_facts['distribution']` | Cần fact gathering, test nhiều OS. |
| MIG-04 | `playbooks/docker.yml` | `docker_container` tên ngắn | Collection/FQCN cần rõ | `community.docker.docker_container` | Kiểm tra SDK/daemon và idempotence. |
| MIG-05 | `group_vars/cloud.yml` | Module EC2 cũ | Boto module deprecated/removed theo collection | `amazon.aws.ec2_instance` | Chọn resource đúng, kiểm tra không tạo trùng. |

Đối với migration lớn, gắn mỗi thay đổi với **porting guide version**, ticket và người review. Một thay đổi không có căn cứ trong docs không nên được gom vào bản nâng cấp chỉ vì “trông hiện đại hơn”.

## 16. Ma trận tương thích trước khi chọn phiên bản mục tiêu

Version của `ansible-core`, collections, Python controller, Python trên managed host, OS, SDK và EE đều có ràng buộc. Mục tiêu không phải “nâng mọi thứ lên mới nhất”, mà là chọn **một tập phiên bản đã được hỗ trợ và kiểm thử**.

| Thành phần | Phải xác minh | Ví dụ hậu quả nếu bỏ qua |
| --- | --- | --- |
| `ansible-core` | Python trên controller, tính năng removed, templating và connection plugins. | Engine không khởi động hoặc role lỗi conditional. |
| Community package `ansible` | Bundle collections và version tương ứng. | Mã chạy trên laptop khác EE. |
| Collection đích | `requires_ansible`, Python/SDK/system requirements, changelog. | FQCN tìm thấy nhưng module không chạy. |
| Managed host | Python interpreter, Linux distro/Windows/OpenSSH, privilege. | Module lỗi dù `--syntax-check` pass. |
| EE image | Digest, ansible-core/collections/packages, trusted registry. | AWX job chạy dependency khác CI. |
| Galaxy/Automation Hub | API version, registry access, CA/signatures và credential. | Không thể cài collection ở build time. |
| Job template/inventory | Project revision, credential, limit, instance group và execution environment. | Job nhắm sai host hoặc thiếu secret. |
| Custom modules/plugins | Python API bị deprecated/removed, `meta/runtime.yml` routing. | Lỗi import trong custom filter/action. |

Một ví dụ thực tế trong [core 2.20 porting guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_core_2.20.html): bản này yêu cầu Python **3.12+ trên controller** và Python **3.9+ cho việc thực thi module phía managed host** theo phạm vi được nêu. Đừng nâng engine trên build runner vẫn dùng Python 3.11 rồi chỉ sửa FQCN; phải kiểm tra runtime trước.

**Giữ bản rollback khả dụng:** lưu phiên bản Python/Ansible/collections/EE cũ và image digest thực tế, cùng bản chụp cấu hình job template trước thay đổi. Quay về phiên bản cũ không phải giải pháp nếu đồng thời đã thực hiện thay đổi resource/database không thể đảo ngược.

## 17. Lab không cần cloud: thay `include` và sửa `include_vars` trong một play

Ví dụ này **không thay đổi host production**, chạy trên Linux controller bằng `connection: local`. Mục tiêu là mô phỏng một playbook chuyển từ `include` cũ sang `include_tasks` và dùng `include_vars` đúng kiểu list trong bản engine mới.

### 17.1. Cấu trúc lab

```text
upgrade-lab/
└── playbooks/
    ├── main.yml
    ├── tasks/
    │   ├── preflight.yml
    │   └── feature.yml
    └── vars/
        └── feature.yml
```

File `playbooks/vars/feature.yml`:

```yaml
---
feature_name: upgrade-sample
feature_message: "Sử dụng action FQCN mới"
```

File `playbooks/tasks/preflight.yml`:

```yaml
---
- name: Kiểm tra biến feature_name sau khi include_vars
  ansible.builtin.assert:
    that:
      - feature_name is defined
      - feature_name == 'upgrade-sample'

- name: In dấu hiệu đã qua static import
  ansible.builtin.debug:
    msg: "Static import đã chạy."
```

File `playbooks/tasks/feature.yml`:

```yaml
---
- name: Đánh dấu đã chạy dynamic include
  ansible.builtin.set_fact:
    feature_ran: true

- name: In thông báo của feature
  ansible.builtin.debug:
    msg: "{{ feature_message }}"
```

### 17.2. Playbook chính

File `playbooks/main.yml`:

```yaml
---
- name: Thử workflow sau khi thay action bị loại bỏ
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    feature_enabled: true

  tasks:
    - name: Nạp biến từ thư mục theo tham số mới
      ansible.builtin.include_vars:
        dir: vars/
        ignore_files:
          - .gitkeep
        extensions:
          - yml
          - yaml

    - name: Import preflight tĩnh
      ansible.builtin.import_tasks: tasks/preflight.yml

    - name: Chỉ include feature khi được bật
      ansible.builtin.include_tasks:
        file: tasks/feature.yml
      when: feature_enabled | bool

    - name: Kiểm tra nhánh động có chạy đúng mong đợi
      ansible.builtin.assert:
        that:
          - (feature_ran is defined) == (feature_enabled | bool)
        success_msg: "Dynamic include và điều kiện hoạt động đúng."
```

Ở đây `import_tasks` dùng cho preflight cố định, `include_tasks` dùng cho nhánh được quyết định tại runtime. `ignore_files` và `extensions` đều là list. `feature_ran` chỉ được tạo bởi task bên trong dynamic include.

### 17.3. Cách chạy và kỳ vọng

Từ thư mục `upgrade-lab`:

```bash
# Kiểm tra trước, không tạo cấu hình trên host khác.
ansible-playbook -i localhost, playbooks/main.yml --syntax-check

# Quan sát danh sách task. Dynamic include có thể không hiện task con.
ansible-playbook -i localhost, playbooks/main.yml --list-tasks

# Chạy nhánh feature enabled.
ansible-playbook -i localhost, playbooks/main.yml

# Chạy nhánh false bằng extra vars JSON để giữ kiểu boolean.
ansible-playbook -i localhost, playbooks/main.yml \
  -e '{"feature_enabled": false}'
```

Kỳ vọng:

- Khi `feature_enabled=true`, `feature_ran` được tạo và assertion cuối pass.
- Khi `feature_enabled=false`, dynamic include bị skip, `feature_ran` không được tạo và assertion cuối vẫn pass.
- Không cần dùng `include` đã bị remove, không có warning về `ignore_files` dạng string.
- `--syntax-check` không đủ để xác nhận nhánh include động; cần chạy cả hai nhánh.
- Nếu thư mục `vars/` không đúng relative context, task nạp biến có thể fail. Sửa path theo ngữ cảnh thực, không dùng `ignore_errors`.

Lab trên được thiết kế cho cú pháp hiện đại và chạy trên `localhost`. Nó không chứng minh riêng mọi phiên bản Ansible hoặc collection trong AWX/CI đều đã tương thích; đó là lý do cần ma trận môi trường ở phần 16.

## 18. Bộ kiểm tra trước và sau thay đổi trong repository

Một đường kiểm tra nâng cấp nên có các mức:

| Lớp | Lệnh/gate | Điều xác minh | Giới hạn |
| --- | --- | --- | --- |
| Phân tích tĩnh | `ansible-playbook --syntax-check` | YAML/action resolution sơ bộ. | Dynamic include/điều kiện/host thật chưa được chạy. |
| Quy tắc migration | `ansible-lint` với `fqcn`/`deprecated-module` | Phát hiện một số tên ngắn, alias và module deprecated. | Không đảm bảo hành vi hai module tương đương. |
| Inventory | `ansible-inventory --graph` | Host/group source được load. | Không kiểm chứng kết nối hay tác vụ runtime. |
| Targeting | `--list-hosts`/`--list-tasks` | Phạm vi/lược đồ task có thể liệt kê. | Dynamic tasks không thể luôn liệt kê đầy đủ. |
| Diff dự kiến | `--check --diff` trên lab/canary | Dự đoán các thay đổi khi module hỗ trợ. | Không thay cho chạy thật; có thể lộ dữ liệu bí mật. |
| Role test | Molecule/converge/idempotence | Trạng thái role trong môi trường thử. | Container không thay thế VM/systemd/Windows/cloud. |
| Integration | VM/staging hoặc sandbox cloud | Connection, SDK, service, host behavior. | Không phản ánh mọi vấn đề production. |
| Canary | Một nhóm host nhỏ, health check và khả năng rollback. | Hành vi trên nền tảng thật theo phạm vi đã duyệt. | Không bảo đảm các nhóm còn lại hoàn toàn giống. |

Một chuỗi lệnh thường dùng trong project đã chuẩn bị đủ files/dependencies:

```bash
ansible --version
ansible-galaxy collection list

ansible-playbook -i inventories/lab.yml \
  playbooks/site.yml --syntax-check

ansible-lint playbooks/site.yml

ansible-inventory -i inventories/lab.yml --graph

ansible-playbook -i inventories/lab.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/lab.yml \
  playbooks/site.yml --check --diff --limit lab-canary
```

**Không chạy trên production chỉ vì syntax-check pass.** Lệnh `--check --diff` có thể bộc lộ nội dung template hoặc biến nhạy cảm; dùng `no_log` và `diff: false` cho các task secret theo chính sách và giới hạn người xem CI logs.

`ansible-lint --fix` có thể tự động đổi FQCN và định dạng, nhưng đó là **thao tác ghi mã**. Chỉ dùng trên nhánh làm việc đã review được, kiểm tra từng diff và sau đó chạy lại test; không tự chạy fix trên toàn bộ production repository rồi merge không đọc.

## 19. Triển khai thay đổi theo đợt và phương án rollback

Khi một module core bị remove hoặc một collection đổi namespace, rollback có hai tầng:

- **Rollback code/dependency:** quay về commit playbook/role, EE image digest và version collections đã biết còn tương thích.
- **Rollback trạng thái hạ tầng:** phục hồi file, service, VM, cloud resource hoặc ứng dụng nếu thay đổi đã được thực thi trên host.

Hai tầng không thay thế nhau. Nếu module EC2 mới đã tạo một instance mới, đổi lại FQCN cũ không tự xóa đúng instance hoặc hoàn nguyên chi phí.

```mermaid
flowchart TD
    A["Ghi nhận baseline code + runtime + kết quả"] --> B["Sửa theo porting guide, pin deps"]
    B --> C["Syntax/lint/lab + role tests"]
    C --> D{"Pass?"}
    D -->|Không| E["Chỉnh tiếp trên branch, không deploy"]
    E --> C
    D -->|Có| F["Canary nhỏ: serial, health, expected diff"]
    F --> G{"Canary pass?"}
    G -->|Không| H["Dừng rollout, xử lý + rollback có kiểm chứng"]
    G -->|Có| I["Mở rộng theo từng batch"]
    I --> J["Kiểm tra drift, log, alerts"]
```

Một kế hoạch release nên chỉ rõ:

1. **Baseline:** commit code cũ, `ansible-core` và collection versions, EE digest, inventory và template ID, output health.
2. **Thay đổi:** danh sách FQCN/parameter/conditional được migrate, links porting guide, người review.
3. **Gate:** syntax/lint, compatibility test, check/diff nếu hỗ trợ, integration trên host tương thích.
4. **Canary:** những host được chọn, `serial`, timeout, health check, ngưỡng dừng, owner trực.
5. **Khi lỗi:** dừng batch tiếp theo, thu thập job events không chứa secrets, quyết định revert code/runtime và restore trạng thái.
6. **Bàn giao:** ghi version mới, công cụ build, pin dependencies, runbook và bài test phòng regression.

Ví dụ giới hạn từng host đối với một play cấu hình đã được review:

```yaml
---
- name: Kiểm tra nâng cấp từng host
  hosts: lab_canary
  serial: 1
  any_errors_fatal: true
  gather_facts: true

  tasks:
    - name: Kiểm tra có thông tin hệ điều hành sau fact gathering
      ansible.builtin.assert:
        that:
          - ansible_facts['distribution'] is defined

    - name: Ghi phiên bản distribution không nhạy cảm
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}: {{ ansible_facts['distribution'] }}"
```

`serial: 1` hạn chế số host một lần nhưng **không tự rollback** các host đã thay đổi. `any_errors_fatal` xử lý lỗi chưa được cứu; nếu đã dùng `rescue` rồi nuốt lỗi, phải chủ động báo trạng thái release không đạt để ngăn batch tiếp theo.

Không tắt `deprecation_warnings`/TLS/host-key validation hoặc cấp System Administrator chỉ để vượt lỗi khi thử phiên bản mới.

## 20. Bảng lỗi chẩn đoán sau migration

| Lỗi hoặc hành vi | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| `ansible.builtin.include` không tồn tại | Action `include` đã remove từ core 2.16. | Chọn `include_tasks`, `import_tasks`, `import_playbook`/role theo semantics. |
| `couldn't resolve module/action 'docker_container'` | Collection đích thiếu hoặc tên ngắn không được resolve. | Cài/pin `community.docker`, dùng `community.docker.docker_container`. |
| `module ... could not be found` dù đã sửa FQCN | EE hiện tại chưa cài collection hoặc dùng collections path khác. | Kiểm tra `ansible-galaxy collection list` trong EE/job runner thật. |
| `unsupported parameters ...` | Module mới đổi schema, tham số hoặc kiểu. | Đối chiếu `Parameters` và changelog, chuyển dữ liệu đúng loại. |
| `ignore_files`/`extensions` không hợp lệ | Dùng chuỗi thay cho list. | Dùng list theo core 2.20; test nạp các file biến. |
| `ansible_distribution is undefined` | Không còn injected fact hoặc fact gathering chưa chạy. | Dùng `ansible_facts['distribution']` và thu thập facts đúng thời điểm. |
| `Conditional expressions must be strings/boolean` | Template/conditional sai kiểu theo engine mới. | Sửa condition có ý nghĩa, bỏ `{{ }}`, không bật compatibility flag lâu dài. |
| Task có `when` giờ skip hoặc chạy sai | `import_tasks` và `include_tasks` có semantics khác. | Test cả nhánh true/false, tags và loop; chọn action thích hợp. |
| `--list-tasks` thiếu task con | Task được nạp động. | Chạy runtime test với inventory lab và log task thực tế. |
| Plugin inventory không tìm thấy | Plugin đổi FQCN/collection thiếu hoặc credential/API sai. | `ansible-doc -t inventory`, kiểm tra config `plugin:` và IAM. |
| `No module named boto3`/SDK lỗi | Collection mới có Python dependency khác hoặc interpreter sai. | Xem `Requirements`, cài vào môi trường thực thi module. |
| EC2 tạo trùng VM sau migration | Chỉ thay tên module, bỏ qua identity/filter/idempotence. | Dừng rollout, đối chiếu resource ID và mapping option cũ/mới. |
| Playbook pass local nhưng lỗi AWX | Project revision/EE digest/collection paths/secret injection khác. | Chạy kiểm chứng trong EE thật và so job settings. |
| `ansible-lint --fix` đổi quá nhiều file | Autofix không phân biệt ngữ nghĩa nghiệp vụ. | Review diff, thu hẹp scope và chạy regression tests. |
| Job chạy nhưng service không healthy | Behavioral/return values khác dù syntax hợp lệ. | Kiểm tra nội dung file, health endpoint, handlers và rollback. |

## 21. Bài tập thực hành

**Bài A — Phân loại ba nhóm thay đổi.** Với các trường hợp `include`, `docker_container` tên ngắn, `ignore_files: ".gitkeep"`, `ansible_distribution` và điều kiện `when: "{{ flag }}"`, ghi rõ cái nào là *removed*, cái nào là *FQCN/namespace issue*, cái nào là *parameter/behavior change*. Nêu link porting guide hoặc module docs phù hợp cho mỗi dòng.

**Bài B — Chuyển action include.** Dùng lab ở phần 17, tạo file `tasks/feature.yml` và `tasks/preflight.yml`. Chạy `--syntax-check` và cả hai nhánh feature enabled/disabled. Giải thích vì sao dynamic include có thể không hiện toàn bộ task ở `--list-tasks` và vì sao static import xử lý `when` khác.

**Bài C — Sửa dữ liệu theo module docs.** Tạo một task `ansible.builtin.include_vars` trong lab với `ignore_files` là chuỗi, rồi thay thành list và thêm `extensions` dạng list. Quan sát giá trị được tải bằng `debug` chỉ với biến không nhạy cảm; không in secret từ inventory production.

**Bài D — Phân tích FQCN.** Cho các công việc copy file, điều khiển Windows service, tạo Docker container, quản lý Kubernetes object và EC2 instance. Viết FQCN chuẩn cho mỗi công việc. Kiểm tra `ansible-doc` và `ansible-galaxy collection list` trong đúng môi trường. Vì sao cài collection mới không đồng nghĩa đủ quyền cloud/Kubernetes?

**Bài E — Tác động Jinja2 2.19.** Viết một điều kiện trả dictionary và một điều kiện trả boolean rõ ràng. Dùng runtime staging tương thích để quan sát khác biệt; sửa `when` sao cho kết quả là boolean, không dùng `ALLOW_BROKEN_CONDITIONALS` như giải pháp dài hạn.

**Bài F — Migrate một role cũ sang EE mới.** Lập bảng versions của engine, collection, Python controller/managed host và EE digest. Liệt kê tất cả callsite cũ, tập dependency đích, kế hoạch test trên canary và điều kiện rollback. Không cần chạy provisioning cloud thật nếu không có lab được phê duyệt.

**Bài G — Tránh sửa nhầm module EC2.** Một playbook cũ dùng module `ec2` có tham số đếm số instance. Đề xuất cách nghiên cứu `amazon.aws.ec2_instance` để vẫn đáp ứng idempotency, tag và scope; giải thích rủi ro tạo trùng VM khi chỉ đổi tên module.

## 22. Câu hỏi tự đánh giá

1. Deprecated khác removed và redirect/tombstone như thế nào?
2. Vì sao cần xem cả `ansible-core` version, `ansible` community version và collection versions?
3. Tại sao một redirect thành công hiện tại không phải bảo đảm tên cũ tồn tại mãi?
4. `include_tasks` và `import_tasks` khác nhau ở thời điểm nạp task, `when` và loop thế nào?
5. Khi nào phải dùng `import_playbook` thay vì `include_tasks`?
6. Vì sao dùng `community.docker.docker_container` không đồng nghĩa module có trong `ansible-core`?
7. Khi chuyển module AWS `ec2` cũ sang `amazon.aws.ec2_instance`, ngoài FQCN cần kiểm tra gì?
8. Tại sao `ignore_files` là list nhưng phiên bản cũ nhận chuỗi vẫn có thể gây lỗi trên bản mới?
9. Điều kiện nào để `ansible_facts['distribution']` có giá trị?
10. Những loại expression nào dễ bị engine 2.19 từ chối?
11. Vì sao `ansible-lint --fix` phải được review diff và kiểm thử hậu điều kiện?
12. Vì sao cập nhật `requirements.yml` chưa chắc cập nhật collections trong AWX job?
13. Có thể dựa hoàn toàn vào `--syntax-check` hoặc `--check --diff` để xác nhận migration không?
14. Một bản rollback code có tự khôi phục cloud resource/service đã thay đổi không?
15. Những bằng chứng nào cần lưu để biết chính xác module/EE version từng chạy trên production?

## 23. Tài liệu tham khảo chính thức

- [Ansible — Core Porting Guides](https://docs.ansible.com/projects/ansible/latest/porting_guides/core_porting_guides.html): thay đổi theo từng phiên bản engine, bao gồm removed, deprecated và behavior.
- [Ansible — Community Porting Guides](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guides.html): gói Ansible và collections đi kèm.
- [Ansible — Core 2.19 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_core_2.19.html): templating engine, conditional, kiểu dữ liệu và trust.
- [Ansible — Core 2.20 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_core_2.20.html): `include_vars`, facts injection, Python và thay đổi hành vi.
- [Ansible — Ansible 9 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_9.html): removal của action `include`.
- [Ansible — Module and Plugin Lifecycle](https://docs.ansible.com/projects/ansible/latest/dev_guide/module_lifecycle.html): deprecation, redirects và tombstones.
- [Ansible — Migrating Content to Another Collection](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_collections_migrating.html): cách maintainer chuyển plugin và khai báo redirect.
- [Ansible — Using Collections in Playbooks](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_using_playbooks.html): FQCN trong module, role, filter và lookup.
- [Ansible Lint — FQCN rule](https://docs.ansible.com/projects/lint/rules/fqcn/): dùng canonical FQCN và giới hạn alias.
- [Ansible Lint — Deprecated Module rule](https://docs.ansible.com/projects/lint/rules/deprecated-module/): phát hiện module deprecated.
- [Ansible — Dynamic Include Tasks](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_tasks_module.html): `include_tasks`, `apply` và runtime include.
- [Ansible — Static Import Tasks](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/import_tasks_module.html): `import_tasks` và semantics tĩnh.
- [Ansible — Import Playbook](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/import_playbook_module.html): import ở cấp playbook.
- [Ansible — Include Variables](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_vars_module.html): parameters và kiểu dữ liệu của `ignore_files`/`extensions`.
- [Ansible — `community.docker.docker_container`](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/docker_container_module.html): FQCN, dependencies và behavior container.
- [Ansible — `amazon.aws.ec2_instance`](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/ec2_instance_module.html): cấu hình, tạo/khởi động EC2 và return values.
- [Ansible — `kubernetes.core.k8s`](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/k8s_module.html): Kubernetes API, dependencies và module.
- [Ansible — Check Mode and Diff Mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): phạm vi dự đoán thay đổi.
- [Ansible Builder Documentation](https://docs.ansible.com/projects/builder/en/stable/): ghim collections và Python/system dependencies trong Execution Environment.

**Ghi nhớ:** Một nâng cấp Ansible đáng tin bắt đầu từ **porting guide theo đúng phiên bản**. Nội dung đã bị loại bỏ phải được thay bằng action/module có ý nghĩa tương đương; tên có redirect nên chuyển sang **canonical FQCN** và cài collection đích; tham số/kiểu dữ liệu thay đổi phải được sửa theo schema mới. Sau mỗi thay đổi, phải xác minh đúng runtime/EE, chạy test logic và hậu điều kiện, triển khai canary và chuẩn bị rollback — không coi việc “hết warning” là bằng chứng hệ thống đã an toàn.
