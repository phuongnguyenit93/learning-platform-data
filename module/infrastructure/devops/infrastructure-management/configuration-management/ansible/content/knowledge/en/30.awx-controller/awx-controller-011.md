# Phân biệt Controller với Automation Hub và Event-Driven Ansible

## 1. Một nền tảng tự động hóa, ba nhiệm vụ khác nhau

Khi đã viết được inventory, playbook, roles và collections để quản lý hạ tầng bằng Ansible, câu hỏi tiếp theo là **làm thế nào để vận hành tự động hóa cho cả nhóm**: ai được chạy, nội dung lấy từ đâu, chạy vào lúc nào và điều gì kích hoạt công việc? Trong hệ sinh thái AWX và Red Hat Ansible Automation Platform (AAP), ba thành phần thường xuất hiện cùng nhau nhưng **không thực hiện cùng một việc**:

- **AWX / Automation Controller:** quản lý và điều phối các lần chạy playbook. Đây là nơi tạo inventory, project, credential, job template, workflow, lịch chạy, phân quyền và xem kết quả job.
- **Automation Hub:** nơi lưu trữ, quản trị và phân phối **automation content** như collections đã được kiểm soát; private automation hub còn có thể là registry cho **execution environment (EE) images**. Nó không phải nơi chính để chạy playbook trên managed nodes.
- **Event-Driven Ansible (EDA):** tiếp nhận sự kiện, đánh giá điều kiện bằng **rulebook**, rồi kích hoạt hành động phù hợp, chẳng hạn gọi **Job Template** tại Automation Controller.

Có thể tóm tắt bằng ba động từ: **Hub cung cấp nội dung → EDA quyết định khi nào phản ứng → Controller tổ chức và thực thi công việc**. Ba thành phần có thể hoạt động độc lập theo một số kịch bản, không phải lúc nào cũng bắt buộc triển khai cùng nhau.

Trong module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, bài học kết nối các kỹ năng inventory, kết nối, playbook, modules, Jinja2, roles, collections, Vault và kiểm tra thay đổi trước khi chạy với kiến trúc vận hành nhiều máy nhất quán ở cấp tổ chức.

Sau bài học, bạn có thể:

1. Giải thích AWX cộng đồng và Automation Controller trong AAP giống và khác nhau ở điểm nào.
2. Chọn đúng thành phần cho nhu cầu **chạy job**, **phân phối nội dung**, hoặc **phản ứng theo sự kiện**.
3. Phân biệt Job Template, Workflow Template, Collection, Execution Environment, Decision Environment và Rulebook Activation.
4. Mô tả luồng từ một sự kiện giám sát đến job chẩn đoán chạy trên hosts staging, kèm inventory và credential được kiểm soát.
5. Nhận diện ranh giới tin cậy giữa nguồn sự kiện, Hub, EDA và Controller; thiết kế quyền tối thiểu, audit và cơ chế tránh chạy lặp.
6. Chẩn đoán sai lệch giữa ba lớp trước khi tìm lỗi trong playbook.

> **Nguyên tắc cốt lõi:** Không dùng một thành phần để thay thế cơ học cho hai thành phần còn lại. Controller biết **chạy gì, ở đâu và bằng quyền nào**; Hub quản lý **mã và runtime được dùng**; EDA biết **sự kiện nào đủ điều kiện kích hoạt hành động**.

## 2. Bản đồ kiến trúc tổng quan

```mermaid
flowchart LR
    DEV["Nhóm phát triển: Git, playbooks, roles"] --> CTRL["AWX / Automation Controller"]
    DEV --> BUILD["Build / kiểm thử collections và EE"]
    BUILD --> HUB["Automation Hub: collections + EE registry"]
    HUB --> EE["Execution Environment được duyệt"]
    EE --> CTRL
    CTRL --> JOB["Job trên execution node / EE"]
    JOB --> HOST["Managed nodes: server, cloud, network, container"]

    MON["Monitoring, webhook, message bus"] --> EDA["Event-Driven Ansible: source + rules + activation"]
    HUB --> DE["Decision Environment / nội dung EDA"]
    DE --> EDA
    EDA -->|"run_job_template / run_workflow_template"| CTRL
    CTRL --> AUDIT["Kết quả job, lịch sử và audit"]
    EDA --> EDALOG["Rule audit / activation logs"]
```

Đây là **sơ đồ logic**, không mô tả chính xác mọi pod, dịch vụ nội bộ hay cách mạng được triển khai. Trong AAP hiện đại, các thành phần có thể truy cập qua **platform gateway** và UI tích hợp. Gateway hỗ trợ cách truy cập và nhận dạng thống nhất; nó **không biến** Automation Hub thành Controller hoặc biến EDA thành tác vụ chạy playbook thông thường.

Ví dụ một lần triển khai thủ công không cần EDA:

```text
Git/project → Job Template tại Controller → EE → inventory/hosts
                     ^
                     |
       Collections và EE image đã được kiểm soát từ Hub
```

Ví dụ một sự cố được xử lý tự động:

```text
Alert → EDA Rulebook Activation → Controller Job Template → EE → host
              |                           |
       xác minh điều kiện           inventory, credential,
       và quyết định kích hoạt      RBAC, kết quả job
```

Ở luồng thứ hai, EDA có thể chỉ **đưa ra quyết định và gửi yêu cầu launch**, còn quyền thực thi thực tế và kết nối đến host do Controller cùng Execution Environment quyết định.

## 3. AWX và Automation Controller: không nên đánh đồng hoàn toàn

### 3.1. AWX là gì?

**AWX** là dự án nguồn mở cộng đồng, cung cấp giao diện web, REST API và task engine trên Ansible. AWX là một trong các dự án upstream của Red Hat Ansible Automation Platform. Nó giúp đội ngũ chia sẻ inventory, playbooks, credentials, lịch chạy và lịch sử job thay vì từng người tự thực hiện `ansible-playbook` trên laptop cá nhân.

Một cách nhìn đơn giản:

```text
ansible-playbook trên terminal:
    người chạy tự chọn command, inventory, vars, credentials

AWX / Automation Controller:
    tổ chức định nghĩa sẵn cấu hình chạy dưới dạng Job Template,
    cấp quyền Launch và xem lại kết quả trong một hệ thống chung
```

### 3.2. Automation Controller trong AAP là gì?

**Automation Controller** là thành phần điều phối thực thi của sản phẩm Red Hat Ansible Automation Platform. Nó cung cấp những khả năng cốt lõi quen thuộc của AWX như job templates, projects, inventories, workflows, schedules, RBAC, API và audit, đồng thời được tích hợp vào bộ sản phẩm, kiến trúc, chính sách hỗ trợ và vòng đời phát hành của AAP.

Không được mặc định rằng **phiên bản AWX cộng đồng nào cũng tương đương 1:1 với một phiên bản Automation Controller thương mại**. Tính năng, API, phương thức cài đặt và khả năng hỗ trợ có thể khác nhau theo đời phát hành. Với production, xem tài liệu **đúng phiên bản đang triển khai**.

| Khía cạnh | AWX | Automation Controller trong AAP |
| --- | --- | --- |
| Bản chất | Dự án nguồn mở cộng đồng | Thành phần trong nền tảng được Red Hat cung cấp và hỗ trợ theo điều kiện sản phẩm |
| Mục tiêu chính | Quản trị, chạy và theo dõi automation jobs | Cùng nhóm nhiệm vụ điều phối thực thi ở cấp doanh nghiệp |
| Đối tượng phát hành | Cộng đồng phát triển AWX | Chu kỳ phát hành và chính sách hỗ trợ của AAP |
| UI/API | Web UI và REST API | UI/API tích hợp trong kiến trúc AAP, có thể đi qua platform gateway |
| Cấu hình job | Project, inventory, credentials, templates và runtime | Project, inventory, credentials, templates và execution environments |
| Tích hợp Hub/EDA | Phụ thuộc khả năng tích hợp và phiên bản, không mặc nhiên có trọn bộ AAP | Có lộ trình tích hợp các thành phần AAP tương ứng |

**Không nhầm với Ansible Tower:** Tower là tên sản phẩm cũ của Red Hat đã được thay bằng Automation Controller trong cách gọi hiện hành. Nếu gặp tài liệu dùng tên Tower, cần đối chiếu phiên bản thay vì áp nguyên lệnh/API cũ.

## 4. Controller thực sự quản lý những đối tượng nào?

Một lần chạy tiêu chuẩn tại Controller thường kết hợp các thành phần:

| Đối tượng | Chứa thông tin gì? | Ví dụ |
| --- | --- | --- |
| **Organization / Team / RBAC** | Ai được xem, chỉnh sửa, sử dụng hoặc launch đối tượng nào | Team Ops được launch template staging, không được sửa credential production |
| **Project** | Mã Ansible đồng bộ từ SCM/Git hoặc nguồn đã cấu hình | Repository có `playbooks/diagnose.yml`, roles và tests |
| **Inventory / Inventory Source** | Host, groups, biến và có thể nguồn dynamic inventory | Nhóm `web_staging` gồm các máy ứng dụng |
| **Credentials** | Quyền SSH, Vault, cloud/API, registry... được hệ thống quản lý | Credential SSH chỉ dành cho staging |
| **Execution Environment** | Image chứa Ansible, collections, Python và hệ thống phụ thuộc | `ee-ops@sha256:<digest>` đã kiểm duyệt |
| **Job Template** | Cấu hình chạy playbook cụ thể với inventory, credentials và EE | `JT - Diagnose catalog staging` |
| **Workflow Job Template** | Sơ đồ liên kết nhiều job/templates và approval nodes | Preflight → canary → triển khai → health check |
| **Schedules / Notifications** | Chạy vào lịch hoặc thông báo tình trạng job | Audit kiểm tra cấu hình mỗi ngày |
| **Jobs / Job Events** | Kết quả các lần chạy, host/task status, lịch sử và thông báo lỗi | Job ID, started/finished, successful/failed |

### Job Template không phải playbook

Playbook là tệp YAML mô tả các plays/tasks. Job Template lưu cấu hình gọi playbook đó trong hệ thống điều phối. Ví dụ:

```text
Job Template: "JT - Diagnose catalog staging"
  Project:          platform-ansible
  Playbook:         playbooks/diagnose-catalog.yml
  Inventory:        staging
  Credentials:      ssh-staging-readonly
  Execution Env:    ee-platform-verified
  Limit:            web_staging
  SCM revision:     commit đã duyệt
  Prompt variables: chỉ alert_id
```

Đây là **bản mô tả cấu hình**, không phải cú pháp import trực tiếp vào Controller. Tên project, inventory và credential phải tồn tại trong hệ thống thực. Với Controller, người được cấp quyền Launch template có thể chạy một thao tác đã chuẩn hóa mà không cần biết private key hay sửa playbook.

Lợi ích chính:

1. **Tái sử dụng:** cùng một playbook được chạy trong những điều kiện đã xác định.
2. **Phân quyền:** chỉ cấp người dùng quyền cần thiết đối với template và các đối tượng liên quan.
3. **Truy vết:** có lịch sử job, người/nguồn kích hoạt và sự kiện thực thi.
4. **Điều phối:** job có thể được chạy thủ công, qua API, lịch hoặc từ một workflow/EDA.

### Workflow Job Template dùng khi nào?

Nếu một quy trình cần nhiều bước có quan hệ thành công/thất bại, ví dụ:

```mermaid
flowchart TD
    A["Preflight & syntax check"] --> B{"Kiểm tra đạt?"}
    B -- Có --> C["Deploy canary"]
    C --> D{"Health check đạt?"}
    D -- Có --> E["Approval / Rollout batch tiếp"]
    D -- Không --> F["Rollback / thông báo"]
    B -- Không --> G["Dừng và tạo ticket"]
```

Thì **Workflow Job Template** phù hợp hơn một Job Template đơn lẻ. Workflow biểu diễn quan hệ và nhánh điều kiện giữa các công việc; nó không phải cơ chế tự **lắng nghe event stream liên tục** như EDA.

Một job có thể được Controller khởi chạy từ lịch, nút Launch, API hoặc webhook tích hợp. Vì vậy, **không phải cứ có webhook là nhất thiết phải dùng EDA**. Dùng EDA khi cần nguồn sự kiện đa dạng, điều kiện đánh giá, lọc, tương quan sự kiện hoặc listener/rulebook có vòng đời rõ ràng.

## 5. Automation Hub: nơi quản trị và phân phối nội dung

### 5.1. Hub giải quyết vấn đề gì?

Khi nhiều nhóm phát triển Ansible, có thể xảy ra các vấn đề: mỗi đội tự tải phiên bản collection khác nhau, role nội bộ bị sao chép, không biết ai chịu trách nhiệm kiểm duyệt module, và EE image mang dependencies không nhất quán.

**Automation Hub** phục vụ việc **tìm kiếm, phát hành, lưu trữ và phân phối nội dung tự động hóa**. Trong AAP, có thể sử dụng:

- **Automation Hub trên Red Hat Hybrid Cloud Console:** truy cập nội dung được Red Hat chứng nhận hoặc xác thực theo chương trình tương ứng và điều kiện đăng ký.
- **Private Automation Hub:** kho do tổ chức quản lý để curate, mirror, phê duyệt, phân quyền và phân phối collections nội bộ hoặc nội dung đã đánh giá; cũng có thể lưu EE container images.

Khả năng và danh mục nội dung phụ thuộc loại Hub, phiên bản và quyền tổ chức. **Không nên đồng nhất** mọi collection trên Hub với “đã được kiểm toán bảo mật cho môi trường của tôi”.

### 5.2. Hub khác Ansible Galaxy như thế nào?

| Tiêu chí | Ansible Galaxy công khai | Automation Hub |
| --- | --- | --- |
| Mục đích | Chia sẻ và khám phá nội dung Ansible cộng đồng | Quản lý/phân phối nội dung trong hệ sinh thái AAP hoặc môi trường tổ chức |
| Chất lượng/phê duyệt | Chất lượng thay đổi theo từng dự án | Có cơ chế nội dung certified/validated và quy trình curate riêng với private hub |
| Kiểm soát phát hành nội bộ | Không tự tạo bước duyệt của tổ chức | Private hub có thể có staging/approval/publication flow và quyền truy cập |
| EE images | Không nên coi Galaxy là registry EE của tổ chức | Private hub có thể cung cấp container registry cho EE |
| Thực thi playbook | Không | **Không** — Hub không phải job runner/Controller |

**Điểm cần tránh:** không đưa SSH password, cloud token, inventory nhạy cảm hoặc Vault password vào một collection để “đóng gói thuận tiện”. Collection nên mang modules, roles, plugins và logic có thể tái sử dụng; credentials được cấp khi thực thi và quản lý quyền truy cập riêng.

### 5.3. Một chuỗi phát hành nội dung có kiểm soát

```mermaid
flowchart TD
    A["Mã collection trong Git"] --> B["Review + sanity/integration tests"]
    B --> C["Đóng gói collection versioned"]
    C --> D["Tải lên private Automation Hub"]
    D --> E{"Được phê duyệt?"}
    E -- Không --> X["Không phân phối"]
    E -- Có --> F["Phát hành collection cho người/CI được phép"]
    F --> G["Build EE: pin ansible-core, collections, dependencies"]
    G --> H["Ký/kiểm tra và đẩy EE image vào registry"]
    H --> I["Controller chạy job bằng EE đã phê duyệt"]
```

Các bước ký, quét lỗ hổng và phê duyệt là **quy trình kiểm soát cần thiết của tổ chức**; tính năng cụ thể phụ thuộc Hub và pipeline đã triển khai. Việc artifact có chữ ký hoặc nằm trong Hub không thay thế kiểm thử chức năng và đánh giá hành vi thực tế.

### 5.4. Collections và Execution Environment không phải cùng một đối tượng

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| **Collection** | Gói Ansible chứa modules, roles, plugins, docs | `community.general`, `ansible.netcommon`, collection riêng của đội |
| **Execution Environment (EE)** | Container image chứa `ansible-core`, collections, Python/system dependencies | `registry.example.invalid/team/ee@sha256:...` |
| **Automation Hub** | Kho quản trị/phân phối collections và, với private hub, có thể có EE image registry | Nguồn artifact để build EE hoặc để Controller pull image |
| **Automation Controller** | Nơi dùng EE và project để chạy job | Job Template lựa chọn EE image tương thích |

Muốn một module mới có trong job, thông thường cần **build hoặc chọn EE** chứa đúng collection và dependencies, hoặc đảm bảo project có cơ chế cài collection được hỗ trợ. **Đăng collection mới lên Hub không làm job đang chạy trong EE cũ tự nhiên có module đó**. Cần kiểm soát version, build và phân phối lại runtime khi phù hợp.

## 6. Event-Driven Ansible: bộ máy đánh giá sự kiện

### 6.1. EDA giải quyết bài toán nào?

Một lịch chạy ở Controller rất hợp với “kiểm tra backup lúc 01:00 mỗi ngày”. Nhưng nhiều tác vụ xuất phát từ sự kiện bất thường:

- Monitoring báo lỗi dịch vụ hoặc đột biến tỷ lệ HTTP 5xx.
- Hệ thống ITSM thay trạng thái một ticket được duyệt.
- Cloud gửi event về cấu hình drift hoặc thay đổi tài nguyên.
- Message bus gửi thông báo queue bị dồn hoặc ứng dụng mất backend.

Với những tình huống này, **Event-Driven Ansible** có thể liên tục nhận event, đánh giá điều kiện được viết trong **rulebooks**, rồi thực hiện một **action**. Trong AAP, việc quản lý rulebook activations thường nằm trong **Event-Driven Ansible controller**, đây là thành phần **khác** với Automation Controller chạy Job Templates.

### 6.2. Các khối cấu thành một rulebook

| Thành phần | Chức năng | Ví dụ |
| --- | --- | --- |
| **Event source** | Nhận dữ liệu từ webhook, Kafka, monitoring, queue... | `ansible.eda.webhook` hoặc event stream đã cấu hình |
| **Event** | Payload đầu vào, thường gồm thông tin sự cố | `severity: critical`, `environment: staging` |
| **Rule / condition** | Chọn những sự kiện đủ điều kiện phản ứng | Sự kiện critical cho dịch vụ catalog ở staging |
| **Action** | Hành động sau khi khớp rule | `run_job_template` hoặc `run_workflow_template` |
| **Rulebook** | YAML chứa nguồn event và điều kiện/hành động | `rulebooks/catalog-alerts.yml` |
| **Decision Environment (DE)** | Container image cho engine EDA, sources, filters, dependencies | DE đã được duyệt, chứa `ansible.eda` và plugin nguồn |
| **Rulebook Activation** | Đối tượng quản lý một rulebook được khởi chạy/lắng nghe | Activation đang ở trạng thái Running |
| **Rule Audit / logs** | Dấu vết event, rule khớp và hành động được gọi | Sự kiện alert-102 kích hoạt job điều tra |

**Phân biệt DE và EE:** Decision Environment phục vụ **đánh giá sự kiện bằng `ansible-rulebook`**; Execution Environment phục vụ **thực thi Ansible playbook của job**. Chúng đều là container images nhưng không nên xem một DE mặc định là EE có thể chạy mọi job hay ngược lại.

### 6.3. EDA có bắt buộc gọi Controller không?

Không. Rulebook engine còn hỗ trợ những hành động như `run_module`, `set_fact`, `post_event` hoặc `print_event` theo phiên bản và kiểu triển khai. `run_job_template`/`run_workflow_template` được dùng khi muốn **ủy nhiệm việc thực thi playbook/workflow cho Controller**.

Điểm rất dễ nhầm: action `run_playbook` được hỗ trợ khi chạy **`ansible-rulebook` qua CLI**, nhưng **không phải action dùng được trong Event-Driven Ansible controller của AAP** theo tài liệu hiện hành. Với AAP EDA controller, hãy chọn action phù hợp như `run_job_template` và cấp kết nối/credential tới Controller.

## 7. Ví dụ end-to-end: sự kiện giám sát → job chẩn đoán staging

Giả sử nhóm vận hành dịch vụ `catalog` tại staging. Khi nguồn monitoring phát một event có `severity: critical`, EDA sẽ kích hoạt một Job Template **chỉ đọc** tại Controller. Template luôn dùng inventory staging và nhóm `web_staging`. Không tự động deploy lại hoặc restart khi chưa có bước xác minh và chính sách khắc phục.

### 7.1. Chuẩn bị Project, Inventory và Job Template

Trong AWX/Automation Controller, tạo các đối tượng minh họa:

```text
Organization:  PlatformOps
Project:       platform-ansible
SCM:           Repository đã review chứa playbooks/diagnose-catalog.yml
Inventory:     staging
Group:         web_staging
Credential:    ssh-staging-readonly
Execution Env: ee-platform-verified
Job Template:  JT - Diagnose catalog staging
Playbook:      playbooks/diagnose-catalog.yml
Limit:         web_staging
```

Lưu ý “read-only” ở tên credential là **ý định thiết kế**; để thật sự chỉ đọc, phải cấu hình tài khoản/SSH và các quyền thao tác tương ứng. Nếu một tài khoản được `sudo ALL` và playbook có command tùy ý, tên credential không bảo vệ hệ thống.

Job Template nên cho phép **Prompt on launch** với đúng biến đầu vào cần thiết, chẳng hạn `alert_id` qua Survey hoặc Extra Variables. Không cho người dùng/event thay `Inventory`, `Credential`, `Limit` hoặc `Execution Environment` nếu điều đó vượt quá phạm vi đã phê duyệt.

### 7.2. Playbook chẩn đoán không sửa dịch vụ

Tệp `playbooks/diagnose-catalog.yml`:

```yaml
---
- name: Kiểm tra readiness dịch vụ catalog tại staging
  hosts: web_staging
  gather_facts: false
  serial: 1

  pre_tasks:
    - name: Kiểm tra mã sự kiện được truyền vào
      ansible.builtin.assert:
        that:
          - alert_id is defined
          - alert_id is match('^[A-Za-z0-9_-]{1,80}$')
        fail_msg: "Mã alert_id không hợp lệ"

  tasks:
    - name: Kiểm tra HTTP readiness ngay trên backend
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/ready
        method: GET
        status_code: [200, 503]
        timeout: 5
      register: readiness
      changed_when: false

    - name: Ghi lại kết quả không nhạy cảm
      ansible.builtin.debug:
        msg: >-
          alert={{ alert_id }}
          host={{ inventory_hostname }}
          readiness_status={{ readiness.status }}

    - name: Coi backend chưa sẵn sàng là thất bại chẩn đoán
      ansible.builtin.assert:
        that:
          - readiness.status == 200
        fail_msg: "Backend không Ready, cần kiểm tra thêm"
```

Playbook không có task cấu hình, restart hay `become`. Nó chạy một lần trên mỗi host thuộc `web_staging`, kiểm tra HTTP từ **máy đích** (do dùng `127.0.0.1` mặc định) và trả job thất bại nếu readiness không đạt. Nếu service không lắng nghe tại URL giả định, hãy đổi thành endpoint của lab. Khi chạy trên production, readiness nội bộ chưa đủ xác nhận đường đi qua load balancer hoặc tác động người dùng; vẫn cần metrics và kiểm tra bên ngoài.

### 7.3. Rulebook lắng nghe sự kiện

Tệp `rulebooks/catalog-alerts.yml`:

```yaml
---
- name: Phản ứng với cảnh báo nghiêm trọng tại staging
  hosts: all
  sources:
    - ansible.eda.webhook:
        host: 0.0.0.0
        port: 5000
  rules:
    - name: Chẩn đoán catalog khi cảnh báo critical
      condition: >-
        event.payload.service == "catalog" and
        event.payload.environment == "staging" and
        event.payload.severity == "critical"
      action:
        run_job_template:
          name: JT - Diagnose catalog staging
          organization: PlatformOps
          include_events: false
          job_args:
            extra_vars:
              alert_id: "{{ event.payload.alert_id }}"
```

Rulebook trên có một **webhook source** dành cho lab và một rule. Khi event phù hợp, nó yêu cầu Controller launch template `JT - Diagnose catalog staging` trong organization `PlatformOps`. `include_events: false` tránh tự động đưa toàn bộ raw event payload vào job; chỉ truyền `alert_id` cần thiết. Job Template phải được cấu hình cho phép nhận Extra Variables/Survey tương ứng, và kết nối từ EDA tới Controller phải có credential đủ quyền launch template đó.

**Cảnh báo an ninh:** điều kiện `event.payload.environment == "staging"` **không phải một biện pháp xác thực**. Người gửi webhook không đáng tin có thể tự đặt trường `environment`, `severity` và `alert_id`. Trước khi dùng production, phải xác thực nguồn event (chẳng hạn authentication/signature/HMAC qua event stream hoặc ingress bảo vệ), giới hạn nguồn mạng, kiểm soát rate và chống replay. Không đặt webhook lab nghe Internet công khai mà không có lớp xác thực phù hợp.

### 7.4. Mẫu sự kiện đầu vào

Payload **minh họa** mà nguồn giám sát gửi:

```json
{
  "service": "catalog",
  "environment": "staging",
  "severity": "critical",
  "alert_id": "alert-102",
  "summary": "Readiness error rate exceeded threshold"
}
```

Tùy source plugin hoặc event stream, payload thực tế có thể được đặt trong `event.payload` hoặc cấu trúc khác. Cần đọc tài liệu source và kiểm tra event được **nhận trong môi trường lab** trước khi viết condition. Nếu event không khớp, Controller sẽ không có job mới: đây có thể là kết quả đúng của rulebook, không nhất thiết là lỗi kết nối.

### 7.5. Tạo Rulebook Activation trong AAP

Theo cách tổ chức AAP 2.6, thao tác logic gồm:

1. Đưa file rulebook vào **Project** phục vụ EDA (có thể cùng repo hoặc repo được kiểm soát riêng).
2. Tạo **Decision Environment** chứa source/filter plugins và dependencies của rulebook.
3. Cấu hình **Event Stream** hoặc đường webhook phù hợp, xác thực bên gửi và ánh xạ source cho activation khi cần.
4. Cấp **credential kết nối đến Automation Controller** cho action gọi Job Template, giới hạn quyền ở đúng template.
5. Tạo **Rulebook Activation** chọn project, rulebook, decision environment, credentials và restart policy phù hợp.
6. Bật activation, quan sát trạng thái **Running**, gửi một event thử nghiệm và đối chiếu **Rule Audit → Job ID/Job Events**.

Vị trí menu có thể thay đổi theo phiên bản AAP. Với triển khai dùng Event Streams, platform gateway có thể là điểm nhận và chuyển event đến activation; không bắt buộc mở trực tiếp cổng 5000 của DE ra ngoài.

### 7.6. Điều gì xảy ra nếu rule khớp nhưng job không chạy?

Kiểm tra theo thứ tự:

- Activation có ở trạng thái Running không? Decision Environment có kéo được image và nạp source plugin không?
- Event có vào đúng source và đúng cấu trúc `event.payload` không? Condition có thực sự match?
- EDA có xác thực được với Controller không? Credential có quyền launch đúng Job Template trong đúng Organization không?
- Template có cho phép nhận `alert_id` qua survey hoặc Prompt on launch Extra Variables không?
- Project, Inventory, Execution Environment và Machine Credential của Controller đã sẵn sàng chưa?
- Có Job ID mới không? Nếu có, lỗi xảy ra tại bước Controller/EE/SSH/playbook chứ không còn ở bước matching sự kiện.

Đây là khác biệt then chốt: **một event được chấp nhận không đồng nghĩa action đã launch thành công; một job được launch không đồng nghĩa playbook hoàn tất; playbook thành công cũng chưa thay thế health check toàn hệ thống**.

## 8. Phân biệt bốn loại “mẫu” và “môi trường”

Tên gọi gần nhau dễ khiến thiết kế hệ thống bị lẫn:

| Đối tượng | Thuộc thành phần | Dữ liệu chính | Vòng đời |
| --- | --- | --- | --- |
| **Ansible playbook** | Mã nguồn trong Project | Plays, tasks, roles, biến | Được review, version và chạy theo yêu cầu |
| **Job Template** | Controller | Playbook + inventory + credential + EE + options | Chạy thủ công, API, schedule hoặc từ EDA |
| **Workflow Job Template** | Controller | DAG gồm jobs/workflows/approvals | Điều phối nhiều bước khi được kích hoạt |
| **Rulebook** | EDA | Sources + conditions + actions | Được nạp bởi rulebook engine |
| **Rulebook Activation** | EDA controller | Rulebook + decision environment + nguồn events + credentials | Có thể lắng nghe dài hạn ở trạng thái Running |
| **Execution Environment (EE)** | Runtime của Controller job | ansible-core, ansible-runner, collections, Python/system deps | Container dùng cho mỗi lần thực thi playbook |
| **Decision Environment (DE)** | Runtime của EDA | ansible-rulebook, sources, filters, rule engine, dependencies | Container chạy rulebook/activation |
| **Collection** | Nội dung Ansible, thường lấy từ Hub | Modules, roles, plugins, docs | Artifact versioned được cài vào runtime phù hợp |

Lưu ý **Rulebook Activation** không phải **schedule**. Activation có thể duy trì listener dài hạn và xử lý nhiều events, còn schedule chạy một job vào thời điểm đã định.

## 9. Phân quyền và ranh giới tin cậy giữa các thành phần

Mỗi thành phần có người dùng, tài nguyên và bề mặt tấn công khác nhau:

### 9.1. Controller: quyền chạy automation

Một người hoặc service account có quyền launch Job Template nên chỉ có thể dùng inventory, credentials và EE mà tổ chức cho phép. Không cần cho người dùng biết giá trị mật khẩu SSH. Credentials được quản lý tập trung và được **injection** lúc chạy theo cơ chế nền tảng; không lưu plaintext trong playbook hoặc ảnh container.

Cần kiểm tra riêng:

- Quyền **Use** credentials, inventory, execution environment và quyền **Launch/Execute** template.
- Khả năng **Prompt on launch** cho inventory, limit, extra vars, credentials hoặc SCM branch.
- Những biến từ EDA/event có thể ghi đè giá trị nhạy cảm hoặc thay đổi đích không?
- Có phân tách staging/production và môi trường approval hay không?

**Ví dụ nguy hiểm:** Job Template được phép nhập tùy ý `limit` và `ansible_become_password` qua Extra Variables, trong khi người gọi EDA hoặc API không được kiểm soát. Một sự kiện giả có thể khiến playbook chạy lên máy ngoài phạm vi dự định. Nên cố định inventory/limit và chỉ nhận tham số có validation rõ.

### 9.2. Automation Hub: quyền công bố nội dung

Quyền publish hoặc thay thế một collection hoặc EE image có thể ảnh hưởng **mọi job sử dụng artifact đó**. Do đó, cần review nguồn gốc, chữ ký/hashes nếu có, test và phân quyền import/publish tách biệt người dùng content.

Chỉ cấp quyền đọc/pull cho Controller và pipeline build khi cần; không cấp quyền ghi vào nội dung được phê duyệt cho mọi user. Pin phiên bản collection và image digest để tránh một bản phát hành mới thay đổi hành vi playbook âm thầm.

### 9.3. EDA: quyền nhận sự kiện và kích hoạt

Event payload là **dữ liệu đầu vào không đáng tin** cho đến khi kiểm tra được nguồn phát. Một rulebook có thể quyết định gọi Job Template, nhưng không nên được phép launch mọi job hoặc nhập credentials production tùy ý.

Cần thiết kế:

- Xác thực webhook/event stream, chỉ nhận từ nguồn giám sát được phép.
- Điều kiện rulebook cụ thể, whitelist giá trị service/environment, không lấy `hosts`/`limit` từ event chưa kiểm chứng.
- Credential của EDA **chỉ có quyền launch** những template cần thiết, không có quyền admin hệ thống.
- Dùng **deduplication**, debounce/throttle hoặc correlation nơi phù hợp để tránh một event flood khởi tạo hàng trăm jobs.
- Kiểm tra lại tình trạng thật trong playbook, không sửa cấu hình chỉ vì event tuyên bố có sự cố.

### 9.4. Platform Gateway không thay thế RBAC từng nghiệp vụ

Trong AAP hiện đại, platform gateway và giao diện thống nhất giúp người dùng truy cập các nhóm chức năng, xác thực và quản lý tài nguyên chung. Nhưng việc đăng nhập được vào gateway **không chứng minh** được phép publish collection, quản trị activation hay chạy job production. Các quyền trên từng đối tượng và hệ thống đích phải được cấu hình/kiểm tra riêng theo phiên bản AAP.

## 10. Chọn thành phần cho các tình huống thường gặp

| Yêu cầu | Thành phần chính | Thành phần có thể kết hợp | Vì sao? |
| --- | --- | --- | --- |
| Chạy playbook nâng cấp định kỳ 01:00 | **Controller** | Hub cho EE/collections | Schedule và Job Template đủ để chạy vào lịch |
| Kỹ sư tự chạy health check có kiểm soát | **AWX/Controller** | Hub | RBAC, inventory và job logs giúp truy vết |
| Chia sẻ một role quản lý cấu hình web cho nhiều nhóm | **Automation Hub** | CI + Builder + Controller | Cần quản lý artifact và phiên bản, không phải tạo job |
| Phân phối EE đã pin Ansible và Python SDK | **Private Automation Hub/registry** | Builder, Controller | Hub lưu/distribute image; Controller sử dụng image |
| Nhận cảnh báo và tự mở job kiểm tra | **EDA + Controller** | Hub cho DE/EE | EDA đánh giá sự kiện; Controller chạy chẩn đoán |
| Nhận event để ghi một thông báo đơn giản | **EDA** | Có thể không cần Controller | Rulebook action như `print_event` hoặc `post_event` có thể đủ |
| Rollout ứng dụng qua staging → approval → production | **Workflow Template tại Controller** | Hub; EDA nếu cần event-trigger | Workflow điều phối các bước và approval |
| Tự chạy remediation trên sự kiện có điều kiện và rollback | **EDA + Controller Workflow** | Hub + monitoring | Cần listener, rule, orchestration, health gate và audit |
| Đồng bộ collection cộng đồng qua quy trình phê duyệt | **Private Automation Hub** | CI/Hub public/Galaxy | Đánh giá rồi mới cho hệ thống dùng |

Nếu không có yêu cầu event-driven, triển khai EDA chỉ để chạy một playbook hằng đêm có thể tăng độ phức tạp không cần thiết. Nếu chỉ muốn chia sẻ collection, tạo thêm một Controller riêng cũng không giải quyết được bài toán phân phối versioned content. Chọn công cụ theo chức năng, không theo tên thương mại.

## 11. Khác biệt giữa Event-Driven Ansible và webhook trực tiếp ở Controller

**Controller** có khả năng khởi chạy job từ API/webhook trong các kịch bản được hỗ trợ. Nhưng có ba mức độ phức tạp khác nhau:

| Cấp độ | Ví dụ | Lựa chọn hợp lý |
| --- | --- | --- |
| Chỉ cần gọi một job với cấu hình cố định | Một CI pipeline sau merge gọi Job Template | Controller API/webhook |
| Cần chạy chuỗi nhiều công việc và approvals | Build → staging → kiểm tra → approval → production | Workflow Job Template |
| Cần lắng nghe nhiều nguồn sự kiện và đánh giá luật trước khi kích hoạt | Alert critical + service catalog + event đã xác thực → job chẩn đoán | EDA Rulebook Activation → Controller |

Không nên đưa logic chọn hàng chục loại sự cố vào một playbook duy nhất rồi để webhook tự truyền tham số tùy ý. Tách **ra quyết định dựa trên sự kiện** khỏi **thao tác thay đổi hạ tầng** giúp kiểm soát và audit rõ hơn.

## 12. Kiểm tra kỹ thuật trước khi tích hợp trong lab

Các lệnh dưới đây minh họa bước chuẩn bị ở **máy có Ansible/CLI tương ứng**, không yêu cầu truy cập hệ thống production:

```bash
# Kiểm tra phiên bản runtime của Ansible và collections.
ansible --version
ansible-galaxy collection list

# Kiểm tra cấu trúc playbook chẩn đoán.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/diagnose-catalog.yml --syntax-check

# Xác định đúng nhóm host sẽ bị tác động.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/diagnose-catalog.yml --list-hosts
```

Với ví dụ `diagnose-catalog.yml`, `alert_id` là biến do EDA truyền vào ở thời điểm launch, nên không có giá trị trong syntax-check vẫn có thể hợp lệ. Khi kiểm tra runtime thủ công, chỉ truyền một `alert_id` giả có định dạng đúng; không dùng alert thật chứa dữ liệu cá nhân hoặc token.

### Trình tự thử nghiệm kiến trúc

1. Đảm bảo playbook chạy đúng **trên staging** với một bộ credential được giới hạn. Kiểm tra job result và các lỗi kết nối.
2. Tạo Project/Inventory/EE/Job Template trong AWX/Controller. Chạy template thủ công trước khi tích hợp EDA.
3. Kiểm tra collection/EE sử dụng đã được đồng bộ từ Hub hoặc registry được duyệt. Đối chiếu phiên bản module trong runtime.
4. Tạo DE và một Rulebook Activation trong EDA. Gửi event mẫu đã được xác thực qua nguồn thử nghiệm.
5. Kiểm tra Rule Audit cho thấy rule match, sau đó đối chiếu Job ID và trạng thái ở Controller.
6. Thử event **không khớp** `severity: info` để bảo đảm không có Job Template nào bị gọi.
7. Thử event critical lặp nhiều lần trong lab và xác nhận cơ chế giảm flood/dedup của tổ chức hoạt động.
8. Chỉ sau khi đã kiểm tra nguồn, quyền, scope, logs và rollback mới mở rộng sang production có approval.

## 13. Các lỗi phân biệt nguồn gốc

| Triệu chứng | Thành phần cần kiểm tra trước | Gợi ý xử lý |
| --- | --- | --- |
| Job Template không có playbook mới sau commit | **Controller Project** | Kiểm tra SCM sync, revision, quyền repo và cấu trúc project |
| Job không tìm thấy module từ một collection đã upload | **EE / Project / Hub** | Kiểm tra EE thực tế có collection/dependencies và version đúng, build/pull lại khi cần |
| Không pull được EE image | **Hub registry / Controller** | Kiểm tra registry URL, image digest, credentials và kết nối mạng |
| Người dùng không được Launch Job Template | **Controller RBAC** | Kiểm tra tổ chức, quyền execute/launch và quyền use đối tượng liên quan |
| Job được launch nhưng không SSH vào host | **Controller Credential / Inventory / Network** | Kiểm tra SSH identity, host key, mạng và target user |
| Event gửi tới hệ thống nhưng activation không chạy | **EDA/Event Stream** | Kiểm tra kết nối nguồn, authentication, activation Running và DE |
| Activation Running nhưng không kích hoạt job | **EDA Rulebook** | Kiểm tra event schema, condition, rule audit và action |
| EDA rule khớp nhưng Controller từ chối launch | **EDA → Controller RBAC/API** | Kiểm tra credential EDA, organization, template name và quyền launch |
| EDA gọi job nhưng thiếu biến `ansible_eda` hoặc `alert_id` | **Controller Template** | Kiểm tra Prompt on launch/Survey và `job_args.extra_vars` |
| Nhiều job chẩn đoán được tạo trong vài giây | **Event Source / EDA** | Kiểm tra event flood, retry, dedup, debounce và giới hạn job |
| Workflow chạy sai nhánh hoặc bỏ qua bước duyệt | **Controller Workflow** | Kiểm tra DAG, điều kiện success/failure, approval và quyền |
| Rulebook hoạt động trên CLI nhưng lỗi trong EDA controller | **EDA loại action / DE** | Kiểm tra action `run_playbook` chỉ dùng trong CLI, dependencies và version rulebook |

### Quy trình khoanh vùng nhanh

```text
Có event tới EDA?
  ├─ Không: kiểm tra source/event stream/ingress
  └─ Có
      └─ Rule có match?
          ├─ Không: kiểm tra payload và condition
          └─ Có
              └─ Controller có Job ID?
                  ├─ Không: quyền launch, template, API, extra_vars
                  └─ Có
                      └─ Job thành công?
                          ├─ Không: project, EE, inventory, SSH/API, task
                          └─ Có: xác minh health thực tế và kết quả nghiệp vụ
```

Một cảnh báo “job thành công” chỉ chứng minh playbook kết thúc theo cách Ansible đánh giá. Nó chưa đủ khẳng định đã khắc phục nguyên nhân cảnh báo, ví dụ tỷ lệ 5xx trên load balancer vẫn tăng. Cần gắn thêm xác minh độc lập và cơ chế thông báo người chịu trách nhiệm.

## 14. Thiết kế vận hành đáng tin cậy

### 14.1. Nguồn sự thật và phiên bản

Mã playbook/role/rulebook nên nằm trong Git và được review. Collections cùng EE/DE images phải có nguồn gốc rõ, versions/digests được kiểm soát. Đừng để một collection cài mới trong Hub thay đổi job đang chạy mà không qua quy trình release của EE.

### 14.2. Quyền tối thiểu

Phân quyền tối thiểu theo **ba lớp**:

- **Người hoặc service identity ở Controller:** chỉ được launch templates cần thiết, trên inventory/credential được duyệt.
- **Người hoặc pipeline ở Hub:** chỉ được publish/approve collections hoặc EE ở namespace/repository có trách nhiệm, tách quyền đọc và quyền xuất bản.
- **Identity của EDA:** chỉ được nhận những nguồn event hợp lệ và launch những templates mà quy trình cho phép; không mặc định là admin.

Đối với managed nodes, credential SSH/cloud/API vẫn cần giới hạn quyền thực sự; RBAC ở Controller không thay thế `sudoers`, IAM hoặc Kubernetes RBAC.

### 14.3. Audit và dữ liệu nhạy cảm

Ghi nhận mối liên hệ **event ID → rulebook/activation → Job Template → Job ID → commit/image digest → host result**. Dữ liệu event, stdout job và kết quả inventory có thể chứa hostname, token hoặc thông tin cấu hình nhạy cảm; quản lý quyền xem log và dùng `no_log: true` nơi cần.

Không in toàn bộ raw event payload lên stdout chỉ để debug trong production. Trong ví dụ, chỉ chuyển `alert_id` và giữ `limit` cố định.

### 14.4. Chống lặp và giới hạn blast radius

Một cảnh báo kéo dài có thể gửi hàng trăm events. Nếu mỗi event gọi cùng playbook remediation không có bảo vệ, hệ thống có thể tạo **remediation loop** hoặc làm xấu thêm sự cố.

Thiết kế production cần:

- Quy tắc dedup theo alert ID/host/service, cửa sổ thời gian hoặc khóa hành động theo khả năng engine.
- Kiểm tra trạng thái thực tế trong playbook trước khi thay đổi; tác vụ nên idempotent.
- Hạn chế `serial`, concurrency, inventory/limit và TTL credentials.
- Phê duyệt đối với hành động nguy hiểm; dừng tự động remediation khi lỗi vượt ngưỡng.
- Giám sát số lần activation restart, event rate và số job thành công/thất bại.

## 15. Bài tập thực hành

### Bài tập 1 — Điền đúng thành phần

Cho các yêu cầu: (a) xem lịch sử jobs đã chạy, (b) xuất bản collection được review, (c) nghe webhook cảnh báo, (d) chạy playbook lúc 02:00, (e) xây dựng EE image và lưu trong registry, (f) orchestration approval/rollback nhiều bước. Với mỗi yêu cầu, chọn AWX/Controller, Automation Hub hoặc EDA làm thành phần chính và giải thích lý do.

### Bài tập 2 — Phân biệt AWX và Controller trong AAP

Viết một bảng nêu ít nhất ba đặc điểm chung (UI, REST API, inventory/Job Templates) và ba điểm cần đối chiếu riêng (vòng đời phát hành, hỗ trợ sản phẩm, tích hợp gateway/Hub/EDA). Không coi mọi phiên bản AWX và AAP là đồng nhất.

### Bài tập 3 — Tạo Job Template staging chỉ đọc

Trong một môi trường AWX/Controller lab, tạo inventory có group `web_staging`, project Git chứa `diagnose-catalog.yml`, một credential SSH giới hạn và EE có collection cần thiết. Tạo `JT - Diagnose catalog staging` với limit cố định, thử launch thủ công bằng `alert_id=alert-102` và xác minh job logs không lộ secrets.

### Bài tập 4 — Gửi sự kiện vào EDA

Trong môi trường lab có rulebook và DE phù hợp, gửi event `critical` của `catalog/staging` và xác minh có Job ID từ Controller. Gửi event `info` hoặc `production` và đảm bảo không kích hoạt template staging. Phân tích điều phải làm nếu nguồn event không có xác thực HMAC/token.

### Bài tập 5 — Thử tình huống collection đã upload nhưng module chưa chạy

Giả sử private Automation Hub có collection mới nhưng job báo `couldn't resolve module/action`. Hãy kiểm tra image/EE được Job Template dùng, version của collection và dependencies. Mô tả quy trình build lại EE, push image được duyệt và cập nhật Job Template.

### Bài tập 6 — Kiến trúc xử lý sự cố an toàn

Thiết kế chuỗi `monitoring → EDA → Controller Workflow → staging diagnosis → approval → production remediation`. Chỉ ra nơi cần event authentication, RBAC, inventory limit, Vault/secret injection, kiểm tra readiness, dedup và audit.

### Câu hỏi tự đánh giá

1. Automation Hub có trực tiếp điều phối playbook chạy trên máy chủ như Controller không?
2. Vì sao Job Template không giống Collection hay Rulebook?
3. Vì sao EDA cần Decision Environment, còn Controller dùng Execution Environment?
4. `run_job_template` và `run_playbook` trong rulebook khác nhau thế nào về môi trường hỗ trợ?
5. Sự kiện có trường `environment: staging` đã đủ chứng minh nguồn gửi được phép kích hoạt job chưa?
6. Nếu event đã match nhưng Job Template không nhận `alert_id`, phải kiểm tra cấu hình gì?
7. Đưa collection lên private Hub có làm job chạy trong EE hiện tại tự có collection mới không?
8. Tại sao một workflow nhiều bước không nhất thiết cần EDA?
9. Platform gateway làm ba thành phần có cùng nhiệm vụ không?
10. Tại sao cần đối chiếu Rule Audit với Job ID và health check sau khi job hoàn tất?

## 16. Kết luận và quy tắc chọn nhanh

Khi xây dựng nền tảng Ansible cho tổ chức, hãy bắt đầu từ **bản chất yêu cầu**:

- Cần **khởi chạy, phân quyền, điều phối, lên lịch, xem lịch sử playbook**? Chọn **AWX/Automation Controller**.
- Cần **lưu trữ, kiểm duyệt và phân phối collections hoặc EE images**? Chọn **Automation Hub**, đặc biệt private hub cho nội dung nội bộ.
- Cần **nghe sự kiện, đánh giá conditions và quyết định hành động**? Chọn **Event-Driven Ansible** với rulebooks, decision environments và activations.

Trong giải pháp nhiều thành phần, Hub phân phối nội dung và runtime đã được kiểm soát; EDA đánh giá sự kiện và có thể yêu cầu Controller chạy job; Controller dùng inventory, credentials và EE để thực thi playbook trên đúng hosts, rồi ghi lại kết quả. Phân tách đúng trách nhiệm giúp dễ bảo trì, bảo mật và kiểm toán, đồng thời giữ các quy trình tự động hóa cấu hình hạ tầng nhất quán.

### Tài liệu tham khảo

- [Red Hat AAP 2.6 — Ansible components](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/discover-ansible_components)
- [Red Hat — Automation Controller overview](https://www.redhat.com/en/technologies/management/ansible/automation-controller)
- [AWX Community Documentation](https://docs.ansible.com/projects/awx/en/latest/)
- [AWX upstream repository](https://github.com/ansible/awx)
- [Red Hat AAP 2.6 — Create Job Templates](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/develop-proc_controller_create_job_template)
- [Red Hat AAP 2.6 — Launch Job Templates](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/develop-proc_controller_launch_job_template)
- [Red Hat AAP 2.6 — Automation Hub namespaces và phê duyệt collection](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/administer-assembly_working_with_namespaces)
- [Red Hat AAP 2.6 — Execution và Decision Environments](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/get_started-con_gs_execution_env)
- [Red Hat AAP 2.6 — Event-Driven Ansible overview](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/administer-assembly_eda_user_guide_overview)
- [Red Hat AAP 2.6 — Rulebook Activations](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.6/administer-assembly_eda_rulebook_activations)
- [Ansible Rulebook Documentation — Actions, bao gồm `run_job_template`](https://docs.ansible.com/projects/rulebook/en/latest/actions.html)
- [Ansible Rulebook Documentation — Variables và passing event data](https://docs.ansible.com/projects/rulebook/en/v1.2.0/variables.html)
