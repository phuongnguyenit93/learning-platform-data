# Phân quyền theo vai trò cho người xem, người chạy và người quản trị

Một tổ chức có thể dùng cùng hệ thống AWX hoặc Automation Controller để quản lý hàng trăm máy Linux, Windows, thiết bị mạng và dịch vụ đám mây. Tuy nhiên, người cần **xem kết quả công việc** không nhất thiết được phép **chạy playbook**, còn người có quyền **chạy một công việc đã kiểm chứng** không nhất thiết được phép **sửa playbook, đổi inventory hoặc xem credential**. Nếu tất cả nhân sự đều được cấp quyền quản trị, lỗi cấu hình hoặc tài khoản bị chiếm quyền có thể gây tác động tới toàn bộ hạ tầng.

**Role-Based Access Control (RBAC)** giúp xác định **ai có thể làm hành động gì trên tài nguyên nào**. Bài học thuộc chương **AWX và Controller** trong lộ trình tự động hóa cấu hình hạ tầng bằng Ansible: inventory, kết nối, playbook, module, biến Jinja2, roles/collections, Ansible Vault và kiểm tra thay đổi trước khi chạy. Trọng tâm ở đây là thiết kế quyền **người xem – người chạy – người quản trị**, kết hợp nguyên tắc **đặc quyền tối thiểu** (*least privilege*) với cách tổ chức vận hành nhiều máy nhất quán.

> **Lưu ý phạm vi:** AWX là dự án nguồn mở upstream; Automation Controller là thành phần điều phối thuộc Red Hat Ansible Automation Platform (AAP). Tên role, màn hình cấu hình, cơ chế phân quyền cấp nền tảng và đường dẫn API có thể khác theo phiên bản. Bài sử dụng các khái niệm và chính sách RBAC ở mức có thể áp dụng chung; khi cấu hình thực tế, phải đối chiếu tài liệu và danh sách quyền khả dụng của **đúng bản AWX/AAP đang dùng**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **authentication** (xác thực danh tính) và **authorization** (cho phép hành động) trong AWX/Automation Controller.
- Giải thích các khái niệm **User, Team, Organization, Resource, Role, Role Assignment** và cách quyền được cấp trên từng tài nguyên.
- Xây ma trận quyền cho người **xem kết quả**, người **chạy Job Template**, người **quản trị phạm vi** và người **quản trị toàn hệ thống**.
- Giới hạn quyền đối với Project, Inventory, Credentials, Execution Environments, Job Templates, Workflow Templates, Schedules và API tokens.
- Phát hiện đường **leo thang đặc quyền gián tiếp**, ví dụ một người có thể sửa mã playbook rồi chạy nó bằng credential có quyền cao.
- Thiết kế kiểm tra tích cực/tiêu cực để chứng minh quyền được cấp **đúng và không vượt phạm vi**, kể cả khi chạy qua CI/CD.
- Lập quy trình onboarding, review định kỳ, offboarding và xử lý sự cố liên quan quyền truy cập.

## 2. RBAC trả lời ba câu hỏi

RBAC không chỉ là lựa chọn một nhãn «Viewer» hoặc «Admin». Mọi quyền cần làm rõ:

1. **Ai?** Một user, team, service account hoặc danh tính đến từ hệ thống SSO.
2. **Được làm gì?** Xem, chạy, sử dụng, tạo, sửa, xóa, quản quyền, xem lịch sử, phê duyệt hay lên lịch.
3. **Trên đối tượng nào?** Một Project, Inventory, Credential, Job Template, Workflow, Organization hoặc tài nguyên cụ thể khác.

Ví dụ một chính sách:

~~~text
Principal : Team "web-operators"
Action    : Execute/Launch
Resource  : Job Template "Restart Web - Staging"
Scope     : Chỉ môi trường staging
Result    : Được chạy template đã được duyệt
            Không được sửa Project/Inventory/Credential
~~~

Trong hệ thống thật, quyền được cấp qua các role/role assignment mà phiên bản sản phẩm hỗ trợ, thay vì khai báo trực tiếp một bản ghi YAML như trên. Đây là **mô hình chính sách để phân tích**, không phải cú pháp có thể import vào AWX/Controller.

### 2.1. Authentication khác authorization

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Người hoặc hệ thống gọi API là ai? | Đăng nhập local, LDAP, SAML/OIDC hoặc token |
| **Authorization** | Danh tính đó được phép thực hiện hành động này không? | User chỉ có quyền đọc Job, không có quyền Execute Job Template |
| **Execution privilege** | Playbook thực thi trên máy đích với quyền gì? | Machine Credential, SSH user, WinRM account, `become` |
| **Change approval** | Thay đổi này đã qua kiểm duyệt nghiệp vụ/vận hành chưa? | Git review, workflow approval, change window |

**Không đánh đồng bốn lớp.** Đăng nhập thành công không có nghĩa được chạy job. Quyền Execute ở Controller cũng không đồng nghĩa user được xem mật khẩu SSH; nhưng một job được phép chạy có thể thực hiện các thao tác theo **credential và mã playbook** của job đó. Một workflow có nút approval vẫn cần chính sách bảo đảm người có quyền approve khác người không được tự ý phê duyệt thay đổi của mình.

## 3. Những đối tượng cấu thành RBAC

### 3.1. User, Team và Organization

- **User:** một danh tính người dùng được xác thực. Tùy phiên bản và cách tích hợp, có thể đến từ identity provider hoặc được quản trị trong hệ thống.
- **Team:** nhóm người dùng có nhiệm vụ chung. Cấp quyền cho team giúp giảm thao tác cấp quyền cho từng cá nhân và đơn giản hóa offboarding.
- **Organization:** phạm vi quản trị tập hợp tài nguyên và nhóm người của một đơn vị. Nó giúp phân chia quyền, nhưng không nên mặc định là ranh giới cách ly tuyệt đối cho mọi dữ liệu hoặc execution node.
- **Service account / API identity:** danh tính được sử dụng bởi CI/CD hoặc automation khác; cần owner, mục đích, quyền hạn, cách bảo vệ và vòng đời token rõ ràng.

Ví dụ:

~~~text
Organization: Platform Operations
  Teams:
    platform-viewers
    staging-operators
    production-operators
    platform-resource-admins

Organization: Network Operations
  Teams:
    network-viewers
    network-operators
    network-resource-admins
~~~

Tên trên chỉ là cách tổ chức minh họa. Chính sách cần xác định người thuộc team nào và tài nguyên thuộc phạm vi nào, không cấp quyền quản trị toàn hệ thống chỉ vì một người là trưởng nhóm kỹ thuật.

### 3.2. Resource và Role Assignment

Tài nguyên trong AWX/Controller có thể gồm:

| Tài nguyên | Chức năng | Rủi ro khi cấp quyền quá rộng |
| --- | --- | --- |
| **Project** | Liên kết và đồng bộ mã playbook/role từ SCM | Cho chạy mã chưa review hoặc đổi repository/revision |
| **Inventory** | Xác định host, group, biến, nguồn động | Chạy nhầm production hoặc sửa biến đích |
| **Credential** | Cấp quyền xác thực đến máy, API, Vault | Mượn quyền mạnh để tác động tài nguyên đích |
| **Execution Environment** | Cung cấp runtime/collections/dependencies | Chạy image không tin cậy hoặc khác phiên bản |
| **Job Template** | Định nghĩa playbook và đầu vào của một job | Chạy task nhạy cảm hoặc thay đổi limit/extra vars |
| **Workflow Job Template** | Ghép nhiều job, điều kiện và approval | Bỏ qua gate kiểm thử hoặc gọi job ngoài phạm vi |
| **Schedule** | Tự động launch theo thời điểm | Chạy ngoài change window hoặc tiếp tục sau thu hồi quyền người tạo |
| **Notification** | Gửi sự kiện/kết quả đến hệ thống khác | Lộ metadata và log tới kênh ngoài ý muốn |
| **Organization/Team** | Quản trị nhóm người và tài nguyên | Lan truyền quyền lớn tới nhiều đối tượng |

Một role thường được gán **cho một principal trên một resource** hoặc ở một scope nhất định. Các role và permission action thực tế có thể khác giữa AWX, Automation Controller và các bản AAP mới với nền tảng danh tính/gateway tập trung. Không suy luận rằng tên role giống nhau luôn có mọi quyền giống hệt nhau.

## 4. Ba nhóm người vận hành và phạm vi quyền

### 4.1. Người xem (*Viewer / Read-only*)

Nhu cầu chính: theo dõi job nào đã chạy, kết quả `successful`/`failed`, số host thay đổi, thời điểm, người khởi chạy và những bằng chứng được phép hiển thị.

**Nên có:** quyền đọc đúng các Job Template, Jobs, Inventories hoặc Project cần theo dõi; truy cập dashboard/log đã được bảo vệ theo vai trò và chính sách.

**Không nên có:** quyền Execute nếu không cần; sửa biến/inventory/SCM, quản credential, chỉnh workflow hoặc cấp quyền cho người khác.

**Lưu ý:** quyền đọc lịch sử hoặc output **có thể tiết lộ dữ liệu nhạy cảm** nếu playbook ghi plaintext, `debug` in secret, output có token hoặc kết quả chứa hostname/địa chỉ nội bộ. Vì vậy không thể mặc định `Read` là quyền hoàn toàn vô hại.

### 4.2. Người chạy (*Operator / Execute*)

Nhu cầu chính: khởi chạy một hoặc một số **Job Template đã được quản trị viên chuẩn hóa**, theo đúng inventory, credential và EE mà tổ chức cho phép.

**Nên có:** quyền Execute/Launch trên template cụ thể; quyền xem trạng thái job do chính sách yêu cầu; quyền chọn giới hạn host hoặc survey **chỉ khi đã được thẩm định**.

**Không nên có:** quyền sửa Project/SCM, thay Machine Credential, chọn inventory production khác, thay EE hoặc sửa nội dung playbook mà không qua review.

**Lưu ý:** quyền Execute là quyền **kích hoạt khả năng của job**, chứ không chỉ quyền bấm một nút. Nếu job chứa tác vụ xóa dữ liệu hoặc dùng credential có quyền domain admin, người Execute có thể gây tác động tương ứng dù không biết mật khẩu. Bởi vậy phải kết hợp RBAC với **giới hạn quyền của credential trên máy đích** và review logic playbook.

### 4.3. Người quản trị (*Resource / Organization Administrator*)

Nhu cầu chính: tạo và bảo trì Project, Inventory, Job Template, workflow, lịch, quyền cho team và cấu hình liên quan trong **phạm vi được giao**.

**Nên có:** quyền quản lý cụ thể trên các resource thuộc tổ chức/dịch vụ mình phụ trách, kèm trách nhiệm review và audit.

**Không nên mặc nhiên có:** quyền quản trị mọi Organization hoặc platform, quản mọi credential, sửa tất cả nền tảng xác thực hay vô hiệu hóa kiểm soát production.

**Lưu ý:** cần phân biệt **Admin của tài nguyên**, **Admin cấp Organization** và **System/Platform Administrator**. Phạm vi và cách kế thừa quyền phụ thuộc phiên bản, không thể thay thế nhau.

### 4.4. Quản trị viên nền tảng (*System/Platform Administrator*)

Quyền rộng nhất thường liên quan cấu hình toàn hệ thống, chính sách xác thực, người dùng/role assignment ở cấp nền tảng, kết nối, cài đặt và các tài nguyên khác. Chỉ nên cấp cho số lượng nhỏ tài khoản vận hành có kiểm soát, bảo vệ bằng MFA/SSO, cơ chế break-glass và audit thích hợp.

Không dùng tài khoản platform admin làm credential cho mọi pipeline và không coi việc «cần chạy một template» là lý do cấp quyền system admin.

## 5. Ma trận quyền tham khảo

Đây là **ma trận chính sách mong muốn**, không phải tên các role built-in được bảo đảm giống nhau ở mọi bản AWX/AAP.

| Hành động | Viewer | Operator staging | Production operator | Resource admin | Platform admin |
| --- | :---: | :---: | :---: | :---: | :---: |
| Xem job/log được cho phép | Có | Có | Có | Có | Có theo phạm vi |
| Launch template kiểm tra staging | Không | Có | Theo nhu cầu | Có nếu được giao | Theo chính sách |
| Launch template thay đổi production | Không | Không | Có, sau gate | Chỉ khi được giao | Chỉ khi có quy trình |
| Đổi inventory/limit ngoài phạm vi | Không | Không | Không | Chỉ phạm vi quản lý | Có nhưng phải audit |
| Sửa playbook trong Git | Không theo RBAC Controller | Không theo RBAC Controller | Không theo RBAC Controller | Theo quyền Git riêng | Theo quyền Git riêng |
| Sửa Project/Job Template | Không | Không | Không | Có theo phạm vi | Có theo nhiệm vụ |
| Cấp/sửa credential | Không | Không | Không | Chỉ đối tượng được giao | Có theo chính sách |
| Gán quyền cho team | Không | Không | Không | Theo scope được phép | Có ở scope nền tảng |
| Thay cấu hình danh tính toàn hệ thống | Không | Không | Không | Thường không | Có |

**Hai điểm không được bỏ qua:**

1. Hàng «Sửa playbook trong Git» **không được AWX/Controller RBAC kiểm soát một mình**. Git repository có cơ chế phân quyền và review riêng. Nếu người chỉ có Execute vẫn sửa được branch mà Project tự sync, họ có thể thay mã thực thi.
2. Quyền xem/log và quyền dùng credential có thể đến từ **nhiều role, team và assignment kế thừa**. Phải đánh giá **quyền hiệu lực** sau khi cộng mọi nguồn cấp, không chỉ kiểm tra một role trực tiếp.

## 6. Thiết kế tách biệt staging và production

Một chính sách thực tiễn là phân biệt hai loại ranh giới:

- **Ranh giới môi trường:** staging khác production về host, secret, nhóm triển khai và gate.
- **Ranh giới chức năng:** người xem, người chạy job đã duyệt và người cấu hình job là những vai trò khác nhau.

Sơ đồ khái niệm:

~~~text
                 SSO / Identity Provider
                           |
                           v
                       Users/Teams
                           |
          +----------------+-----------------+
          |                |                 |
          v                v                 v
      Viewers       Staging Operators   Production Operators
          |                |                 |
          |           Execute only      Execute only,
          |           staging jobs      sau approval
          |                |                 |
          v                v                 v
      Read Jobs       Staging Templates  Production Templates
                         |                 |
                  Staging Inventory    Prod Inventory
                  Staging Credential   Prod Credential
                         |                 |
                         +---------+-------+
                                   |
                             Reviewed Project
                             Pinned EE image
                                   |
                              Managed Hosts

     Resource Admins: bảo trì một phạm vi template/inventory
     Platform Admins: quản trị hệ thống, không dùng cho CI thường ngày
~~~

**Không nhất thiết phải tạo hai Controller** chỉ vì có hai môi trường: một Controller có thể quản lý nhiều Inventory, Job Templates và roles. Tuy nhiên với yêu cầu cách ly đặc biệt, tổ chức có thể chọn nhiều deployment/tenant hoặc control plane riêng. Quyết định dựa trên threat model, phạm vi tổ chức, rủi ro tài khoản bị chiếm quyền và yêu cầu compliance.

### 6.1. Cách chia tài nguyên

| Tài nguyên | Staging | Production |
| --- | --- | --- |
| Project | Cùng repo nhưng revision đã review | Cùng revision được promote |
| Inventory | `web-staging` | `web-production` |
| Credential | `ssh-staging`, secret staging | `ssh-production`, secret production |
| EE | Image/digest đã thử nghiệm | Cùng image/digest được duyệt |
| Apply template | `Apply Web - Staging` | `Apply Web - Production` |
| Verify template | `Verify Web - Staging` | `Verify Web - Production` |
| Execute role | Team staging-operators | Team production-operators |
| Approval | Theo quy trình lab | Có gate và người có thẩm quyền |

Đừng dùng inventory `all` và cho operator nhập tuỳ ý `--limit` rồi coi đó là cách phân tách môi trường. Nếu Job Template có thể chạy vào mọi host, limit là **một trường chọn** chứ không phải ranh giới bảo mật vững chắc khi người được phép launch còn có thể tùy biến nó.

## 7. Thực hành mô phỏng: ba loại tài khoản và hai Job Template

Giả sử đội vận hành muốn quản một dịch vụ web mẫu. Hai job:

- `Verify Web - Staging`: chỉ đọc trạng thái Nginx và HTTP health, cho phép Viewer xem kết quả, Operator staging được chạy.
- `Apply Web - Production`: chỉnh cấu hình web trên host production, chỉ cho phép Production Operator chạy **sau** gate được phê duyệt.

### 7.1. Repository Ansible tối giản

~~~text
web-automation/
├── playbooks/
│   ├── verify-web.yml
│   └── configure-web.yml
├── inventories/
│   ├── staging/hosts.yml
│   └── production/hosts.yml
└── requirements.yml
~~~

Ví dụ inventory staging trong `inventories/staging/hosts.yml`:

~~~yaml
---
all:
  children:
    web_servers:
      hosts:
        web-stage01.example.invalid:
          ansible_host: 192.0.2.41
        web-stage02.example.invalid:
          ansible_host: 192.0.2.42
~~~

Địa chỉ `192.0.2.0/24` và tên miền `.invalid` chỉ là dữ liệu tài liệu. Thay bằng host lab thực tế được phép; không dùng các ví dụ trên để tác động production.

### 7.2. Playbook chỉ đọc để thử quyền Execute

~~~yaml
# playbooks/verify-web.yml
---
- name: Kiểm tra trạng thái dịch vụ web trong lab
  hosts: web_servers
  gather_facts: false

  tasks:
    - name: Đọc thông tin dịch vụ
      ansible.builtin.service_facts:

    - name: Xác minh Nginx đang chạy
      ansible.builtin.assert:
        that:
          - "'nginx.service' in ansible_facts.services"
          - "ansible_facts.services['nginx.service'].state == 'running'"
        fail_msg: "Nginx chưa ở trạng thái running"

    - name: Thử health endpoint HTTP nội bộ
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200
        return_content: true
        timeout: 5
      register: health
      changed_when: false
      retries: 3
      delay: 3
      until: >-
        (health.status | default(0)) == 200 and
        (health.content | default('') | trim) == 'ready'
~~~

Playbook trên **giả định** đã có Nginx trên máy Linux dùng systemd, cổng 8080 và endpoint trả body `ready`. Nó không cài hay cấu hình dịch vụ. Nếu muốn chạy trên Windows hoặc network OS, thay bằng các module phù hợp với nền tảng; không mặc định `service_facts` hoặc `uri` hoạt động trên mọi managed node.

Đây là template thử quyền Execute an toàn hơn một template có thể xóa file hoặc sửa mạng. Tuy nhiên, một job đọc trạng thái vẫn sử dụng network và credential nên chỉ được chạy trong lab được phép, và có thể thấy thông tin hạ tầng được phân quyền.

### 7.3. Một playbook apply minh họa sự khác biệt đặc quyền

~~~yaml
# playbooks/configure-web.yml
---
- name: Bảo đảm file đánh dấu cấu hình web đã được triển khai
  hosts: web_servers
  become: true
  gather_facts: false
  serial: 1

  tasks:
    - name: Tạo thư mục metadata cấu hình
      ansible.builtin.file:
        path: /etc/web-automation
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Ghi revision được cấp qua inventory hoặc pipeline
      ansible.builtin.copy:
        dest: /etc/web-automation/revision
        content: "{{ configuration_revision }}\n"
        owner: root
        group: root
        mode: "0644"
~~~

Đoạn này chỉ minh họa quyền **ghi file trên host** và không cấu hình Nginx thật. Để chạy thành công cần khai báo `configuration_revision`, credential kết nối có quyền `become` và host Linux thích hợp. Trong quy trình sản xuất, revision nên được lấy từ commit đã kiểm chứng, có kiểm tra kiểu/độ dài và hậu kiểm. Người chỉ có quyền Execute trên `Verify Web` **không cần quyền launch** playbook apply này.

**Bài học bảo mật:** việc giấu mật khẩu khỏi operator **không làm cho credential trở nên vô hại**. Nếu operator có thể tạo/sửa Job Template hoặc thay Project để chạy một playbook khác, họ có thể tận dụng quyền trên host mà credential đó sở hữu.

### 7.4. Gán quyền bằng giao diện theo đúng phiên bản

Trong một AWX/Controller lab, có thể triển khai theo các bước **khái niệm** sau:

1. Tạo Organization phù hợp; kết nối SSO hoặc tạo các tài khoản thử nghiệm đã được phê duyệt.
2. Tạo ba Team: `web-viewers`, `web-staging-operators` và `web-resource-admins`.
3. Tạo Project trỏ tới repository thử nghiệm, Inventory `web-staging`, Machine Credential cho lab và một EE đã được kiểm tra.
4. Tạo Job Template `Verify Web - Staging` trỏ tới `playbooks/verify-web.yml` với inventory và credential staging.
5. Cấp cho Team `web-viewers` **chỉ quyền đọc** các kết quả/tài nguyên được phép xem.
6. Cấp cho Team `web-staging-operators` **quyền Execute/Launch trên chính Job Template verify**, không cấp Edit Project hay quyền quản inventory/credential.
7. Cấp cho Team `web-resource-admins` những quyền quản trị **có phạm vi** để bảo trì Project/Job Template staging theo phân công, không dùng role system administrator nếu không cần.
8. Đăng nhập thử bằng từng danh tính để kiểm tra cả hành động được phép **và** hành động bị từ chối.

Màn hình cấp quyền có thể dùng tên **Roles**, **Access**, **Users/Teams** hoặc **Role Assignments** và cấu trúc khác nhau giữa AWX/Controller/AAP gateway. Cần chọn role theo **permission và scope hiển thị trong bản cài thực**, không suy diễn vị trí menu hay nhãn mặc định.

## 8. Ma trận kiểm thử quyền: phải kiểm tra cả trường hợp bị từ chối

Một chính sách RBAC chỉ được xem là kiểm chứng khi có **positive tests** và **negative tests**. Ví dụ cho lab:

| Trường hợp kiểm tra | Viewer | Staging Operator | Staging Resource Admin |
| --- | --- | --- | --- |
| Đăng nhập bằng danh tính riêng | Cho phép | Cho phép | Cho phép |
| Xem Job của `Verify Web - Staging` trong scope | Cho phép | Cho phép | Cho phép |
| Launch `Verify Web - Staging` | **Từ chối** | Cho phép | Cho phép nếu có phân quyền |
| Sửa Git Project URL/revision trong Controller | **Từ chối** | **Từ chối** | Cho phép trong scope |
| Sửa Inventory source/host vars | **Từ chối** | **Từ chối** | Chỉ khi được giao |
| Xem plaintext Machine Credential | **Từ chối** | **Từ chối** | Không mặc định cho phép |
| Tạo Job Template tùy ý dùng credential mạnh | **Từ chối** | **Từ chối** | Phải có policy riêng |
| Launch `Apply Web - Production` | **Từ chối** | **Từ chối** | **Từ chối** nếu chỉ quản staging |
| Gán quyền System/Platform Admin | **Từ chối** | **Từ chối** | **Từ chối** |

Những ô «Cho phép» thể hiện **kỳ vọng sau khi gán role phù hợp**, không phải hành vi mặc định của AWX/AAP. Không có lý do để gán quyền rộng cho một user chỉ vì test đang thất bại; hãy sửa role/scope theo policy đã được duyệt.

### 8.1. Quy trình kiểm thử thủ công

1. Đăng nhập bằng tài khoản viewer: mở trang Job được phép và đọc kết quả; thử launch verify và xác nhận bị từ chối.
2. Đăng nhập bằng operator: launch verify-only trên lab, lưu Job ID; thử sửa Inventory, Project, Credential và xác nhận bị từ chối.
3. Đăng nhập bằng resource admin: sửa một thuộc tính của **tài nguyên lab** trong phạm vi, kiểm tra change được audit; xác nhận không được cấp quyền ngoài scope.
4. Đăng nhập bằng user thuộc một Team khác: xác nhận không xem được dữ liệu nhạy cảm/Job của tổ chức khác trừ trường hợp được policy cho phép.
5. Thử một user thuộc **hai Team**; kiểm tra quyền hiệu lực do các assignment cộng lại có vượt dự kiến không.
6. Sau khi thu hồi membership/role, xác nhận hành động trước đó không còn hợp lệ, kể cả qua API và session/token theo cơ chế của phiên bản.

**Tuyệt đối không thử quyền bằng cách chạy một Job Template có thể xóa dữ liệu thật.** Dùng template thử nghiệm chỉ đọc, môi trường lab hoặc đối tượng tài nguyên được tạo riêng để test RBAC. Với API test, đừng gửi yêu cầu thay đổi vào production chỉ để xác nhận hệ thống có trả lỗi.

### 8.2. Kiểm thử qua API

Giao diện không phải cổng vào duy nhất. Một số người dùng không thấy nút Launch nhưng vẫn có thể thử gọi API bằng token. Hệ thống phải **kiểm tra quyền ở phía server**.

Ví dụ ý tưởng, chỉ dùng với endpoint **read-only** và token của tài khoản thử nghiệm:

~~~bash
# Đường dẫn minh họa cho triển khai hỗ trợ API dạng /api/v2.
# Endpoint thực tế phụ thuộc phiên bản AWX/AAP/gateway.
# Cấp USER_TOKEN qua secret manager; không in token trong log.
curl --silent --show-error \
  --header "Authorization: Bearer $USER_TOKEN" \
  "https://controller.example.invalid/api/v2/job_templates/42/"
~~~

ID `42` và hostname `.invalid` chỉ là placeholder. Đọc được metadata của template khi role cho phép **không đồng nghĩa** có quyền Execute. Để kiểm thử yêu cầu bị từ chối đối với hành động có tác dụng phụ, hãy tạo Job Template **verify-only trong lab** và dùng tài khoản/role được tách biệt, ghi nhận HTTP status, response và audit ID. Cũng cần tính đến API có thể trả `403`, `404` hoặc phản hồi khác khi che giấu resource; tiêu chí chính là **không thực thi hành động trái phép**, không phải ép một mã status cố định.

## 9. Năm đường leo thang đặc quyền gián tiếp cần kiểm tra

### 9.1. Sửa mã nguồn nhưng chỉ có quyền Execute trong Controller

Một Operator không được quyền Edit Job Template nhưng lại có quyền push code vào branch mà Project tự đồng bộ. Họ có thể thay một task bình thường thành task gọi API nhạy cảm hoặc sao chép tệp mà credential của Job có quyền đọc.

**Phòng ngừa:** bảo vệ Git branch, review pull request, pin revision khi chạy production, tách quyền sửa SCM khỏi quyền launch và giám sát Project sync. RBAC ở Controller **không tự bảo vệ Git repository**.

### 9.2. Chọn sai Inventory hoặc thay đổi các biến có thể nhập khi launch

Một Job Template được cấu hình dùng Inventory staging, nhưng người launch được phép chọn inventory khác hoặc nhập `extra_vars` tùy ý; playbook dùng biến đó để chọn host, URL, đường dẫn file hoặc chế độ `state: absent`.

**Phòng ngừa:** chỉ bật prompt/survey cần thiết, xác thực dữ liệu bằng `assert`/argument specs, cố định hoặc giới hạn inventory, tách template production và không coi `--limit` là biên giới bảo mật độc lập.

### 9.3. Dùng credential mạnh cho một job có input tùy ý

Một Machine Credential có quyền `sudo` rộng hoặc account Windows đặc quyền cao được gắn với Job Template có thể thực thi mã do người dùng nhập.

**Phòng ngừa:** cấp đúng quyền cho credential trên host đích, dùng service account chuyên trách, giới hạn playbook/roles được chạy, review template và bảo vệ input. Credential object có thể che mật khẩu nhưng **không giới hạn bản chất hành động mà account trên máy đích thực thi được**.

### 9.4. Thay Workflow, Schedule hoặc Notification

Một người không được chạy production trực tiếp nhưng có quyền sửa workflow hoặc schedule liên kết tới production template, dẫn đến tác động tương đương qua đường gián tiếp.

**Phòng ngừa:** review quyền sửa Workflow Job Template và Schedule, bảo vệ approval nodes và định nghĩa rõ ai được phép thay đổi đồ thị công việc. Notification endpoint cũng cần kiểm soát vì job log/metadata có thể bị gửi đến nơi không mong muốn.

### 9.5. Dùng Execution Environment hoặc plugin không đáng tin

Một EE image chứa mã tùy biến (collections, callback, dependencies) được cấp quyền truy cập secret và mạng từ job. Nếu người dùng có thể thay image registry/tag không được kiểm soát, cùng playbook có thể chạy mã khác.

**Phòng ngừa:** pin EE image digest, dùng registry tin cậy, kiểm soát quyền chỉnh EE, review collections/plugins và ràng buộc cùng image đã qua kiểm thử giữa staging và production.

**Kết luận:** kiểm tra RBAC phải xét cả **đồ thị quyền đi gián tiếp qua Project, Inventory, Credential, Job Template, Workflow, Schedule, EE, Git và token API**.

## 10. Quyền đối với Credential và Ansible Vault

Thông tin xác thực là phần đặc biệt nhạy cảm. Trong nhiều quy trình AWX/Controller:

- Người quản trị được phép tạo/cấp credential theo scope có thể không cần xem lại plaintext secret sau khi lưu.
- Người chạy một template được cấp sẵn credential có thể **sử dụng khả năng của credential** thông qua job mà không nhận trực tiếp mật khẩu.
- Một job thực thi task do người chạy hoặc người sửa mã có thể kiểm soát phải được xem là vùng có khả năng tác động tương ứng với credential.
- Vault Credential (hoặc cách cấp mật khẩu Vault khác theo sản phẩm) cho phép giải mã dữ liệu `!vault` hoặc encrypted files khi job chạy, nhưng không thay thế `no_log` và kiểm soát log.

Ví dụ biến bí mật trong playbook:

~~~yaml
- name: Render file cấu hình chứa token ở nơi được phép
  ansible.builtin.template:
    src: templates/widget-secrets.ini.j2
    dest: /etc/widget/secrets.ini
    owner: root
    group: widget
    mode: "0640"
  no_log: true
~~~

Đây là đoạn task Linux minh họa; giả định tài khoản `widget` và thư mục/role/template đã tồn tại. `no_log: true` giúp giảm nguy cơ lộ output task, **không bảo đảm** ngăn mọi đường rò rỉ từ ứng dụng, file đích, callback tùy biến, backup, EE hoặc người có quyền sửa mã.

### 10.1. Nguyên tắc cấp quyền bí mật

| Nhóm | Nên được cấp | Không nên được cấp |
| --- | --- | --- |
| Viewer | Job status/metadata cần cho vận hành | Nội dung credential hoặc secret từ job log |
| Operator | Quyền Execute template đã được kiểm soát | Quyền thay credential hoặc chọn secret production bất kỳ |
| Credential manager | Quản lý đúng credential được giao | Quyền sửa mọi project/job nếu không cần |
| Production approver | Xem evidence và quyết định approve | Mật khẩu root/Domain Admin chỉ để duyệt |
| CI service account | Quyền gọi đúng workflow/template cho môi trường | System admin hoặc token dài hạn không giám sát |

Phân quyền credential không được đánh giá tách rời người có quyền thay **code** và **đầu vào job**. Nếu ai đó có thể chỉnh Project chạy với credential mạnh, quyền đó cần review ở cấp độ tương đương quyền thao tác trực tiếp với hệ thống đích.

## 11. RBAC trong CI/CD: ai được chạy, ai được duyệt?

Một quy trình triển khai cấu hình có thể như sau:

~~~text
Developer chỉnh playbook qua pull request
                  |
                  v
           Code review / lint
                  |
                  v
            Staging Apply Job
                  |
                  v
            Staging Verify Job
                  |
              PASS ?
               / \
             No   Yes
             |     |
             v     v
           Stop  Production Approval
                         |
                         v
                  Prod Pre-check Job
                         |
                         v
                  Prod Canary Job
                         |
                         v
                  Post-check / rollout
~~~

Phân vai:

1. **Developer** được sửa Git theo PR/review, không vì thế có quyền launch production.
2. **Staging operator/CI account** có quyền Execute những template staging cần thiết.
3. **Approver** xem evidence staging, phạm vi thay đổi và rollback plan để cho phép production; không tự động có quyền sửa credential.
4. **Production operator/CI account** chạy template production đã được duyệt, theo canary/batch và phạm vi giới hạn.
5. **Resource admin** bảo trì template/workflow trong scope, còn **platform admin** quản hệ thống và quyền rộng với cơ chế audit riêng.

**Một node approval không đủ chứng minh tách biệt nhiệm vụ.** Nếu người launch workflow cũng có thể chỉnh node approval, tự phê duyệt hoặc thay credential được dùng, cần thêm biện pháp quyền, chính sách hoặc cơ chế phê duyệt độc lập. Cách workflow approval/RBAC vận hành thay đổi theo phiên bản, nên phải test chính tình huống đó.

### 11.1. API token của pipeline

Token CI/CD cần:

- Thuộc danh tính riêng, có owner và mục đích rõ ràng.
- Chỉ có quyền launch template/workflow được phép và xem trạng thái cần thiết.
- Lưu trong secret manager hoặc protected CI variables; không commit trong Git.
- Có giới hạn thời hạn/quy trình rotate và khả năng thu hồi.
- Không có quyền sửa Project, Credential, RBAC, hệ thống danh tính hoặc production inventory ngoài nhiệm vụ.

API trả mã HTTP thành công khi **tạo yêu cầu launch** không chứng minh Job đã chạy thành công. Pipeline phải theo dõi **Job ID và trạng thái cuối**, đồng thời xác minh hậu kiểm ứng dụng/mạng tương ứng.

## 12. Đăng ký quyền, kiểm tra và audit

Một tổ chức có thể theo dõi từng yêu cầu cấp quyền trong hệ thống quản trị thay đổi hoặc IAM:

~~~yaml
# Minh họa dữ liệu hồ sơ quyền; KHÔNG phải cú pháp role import của AWX/AAP
access_request:
  principal: "team:web-staging-operators"
  resource_type: job_template
  resource_name: "Verify Web - Staging"
  requested_action: execute
  environment: staging
  business_owner: "web-platform"
  approver: "web-platform-lead"
  justification: "Hậu kiểm sau phát hành staging"
  review_cadence: quarterly
~~~

Khi duyệt quyền, cần ghi:

- **Principal:** ai hoặc team nào được cấp?
- **Resource và scope:** tài nguyên/organization nào, môi trường nào?
- **Action/role:** được đọc, launch, use, modify hay administer?
- **Mục đích và owner:** công việc nào yêu cầu quyền?
- **Người duyệt:** có quyền duyệt độc lập và phù hợp không?
- **Thời điểm:** ngày bắt đầu, thời hạn nếu cần, chu kỳ review.
- **Evidence:** test hành động cho phép/từ chối và audit event.

Không nên chỉ lưu một ảnh chụp màn hình role assignment. Phải có khả năng truy lại **quyền hiệu lực** của user sau khi cộng quyền từ các team và role khác nhau.

### 12.1. Sự kiện nào cần audit?

| Hoạt động | Lý do cần theo dõi |
| --- | --- |
| User login và thất bại xác thực | Phát hiện truy cập bất thường |
| Thêm/xóa Team membership | Quyền có thể thay đổi gián tiếp |
| Gán/gỡ role assignment | Biết ai đã cấp hoặc thu hồi quyền |
| Sửa Project/SCM URL/branch | Có thể thay mã thực thi |
| Sửa Inventory/variables/sources | Có thể thay phạm vi host và dữ liệu |
| Sửa Credential hoặc cách cấp secret | Ảnh hưởng khả năng truy cập máy/API |
| Sửa Job/Workflow Template, Schedule | Có thể đổi quyền năng của job hoặc lịch chạy |
| Thay EE image/registry | Có thể thay dependency hoặc code thực thi |
| Launch/Cancel Job, approval action | Đối chiếu người, thời điểm và kết quả |
| API token creation/revocation | Quản vòng đời quyền tự động hóa |

AWX/AAP có các cơ chế lịch sử Job và các thông tin quản trị theo phiên bản, nhưng **không mặc định** mọi hành động trong bảng được lưu vô thời hạn hay xuất tự động đến SIEM. Phải thiết kế retention, tích hợp audit và bảo vệ dữ liệu theo quy định của tổ chức.

## 13. Onboarding, thay đổi vị trí và offboarding

### 13.1. Khi cấp quyền lần đầu

1. Xác nhận nhiệm vụ và môi trường mà nhân sự cần truy cập.
2. Dùng Team theo chức năng thay vì cấp từng quyền trực tiếp nếu policy cho phép.
3. Chọn role hẹp nhất đáp ứng nhiệm vụ; tránh cấp Admin để xử lý lỗi thiếu Execute.
4. Kiểm tra cả quyền tích cực và quyền bị từ chối bằng tài khoản thử tương đương.
5. Ghi người duyệt, lý do, owner và thời hạn review.

### 13.2. Khi thay đổi vai trò

Nếu một operator staging chuyển sang nhóm production:

- Không chỉ **thêm** Team production; phải đánh giá Team staging và các quyền trực tiếp không còn phù hợp.
- Kiểm tra quyền kế thừa hoặc Role Assignment còn sót.
- Review các API tokens, lịch chạy và credential liên quan.
- Thử nghiệm lại điều kiện được phép/bị từ chối với quyền hiệu lực mới.

### 13.3. Khi rời nhóm hoặc ngừng sử dụng

Thu hồi Team membership, role assignment, session/token theo cơ chế sản phẩm và quyền ở SCM/SSO/secret manager tương ứng. Kiểm tra account có đang sở hữu Schedule, webhook hoặc job automation cần bàn giao hay không; không xóa nhầm các công việc phục vụ sản xuất mà không có kế hoạch thay thế.

**Thu hồi một role không đương nhiên thu hồi mọi khả năng truy cập** nếu danh tính còn API token, được gán quyền qua team khác, hoặc có credentials độc lập ngoài Controller. Phải kiểm tra theo một checklist nhiều hệ thống.

## 14. Lỗi thường gặp khi phân quyền

| Triệu chứng | Khả năng nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Viewer không thấy một Job cần xem | Thiếu role Read trong đúng scope, hoặc job thuộc resource khác | Đối chiếu organization, template, inventory và role assignment |
| Operator thấy template nhưng không launch được | Có Read nhưng thiếu Execute, hoặc thiếu prerequisite permission | Kiểm tra role thực tế và cấu hình template/credential |
| Operator launch được nhầm production | Role gán nhầm, template cho prompt inventory hoặc workflow rộng | Thu hẹp assignment và input; kiểm tra đường gián tiếp |
| User bị từ chối trên UI nhưng API vẫn cho phép | Sai giả định về quyền hiệu lực hoặc endpoint | Test phía server và audit; xem token/team roles |
| Người có Execute thay được mã job | Có quyền Git/Project/Workflow gián tiếp | Review SCM permissions, Project sync, template edit |
| Một user vẫn có quyền sau khi gỡ role trực tiếp | Có role từ Team/Organization khác | Đánh giá đầy đủ effective permissions |
| Job chạy thất bại «permission denied» ở host | Credential/SSH user thiếu quyền trên managed node | Tách lỗi quyền Controller với lỗi `become`/sudo/WinRM |
| Job chạy thành công nhưng log bị lộ secret | Playbook in biến nhạy cảm, output callback, quyền Read quá rộng | Sửa task, `no_log`, log policy và phân quyền xem |
| Không tìm thấy menu Role như tài liệu cũ | Phiên bản AAP/gateway UI khác | Đối chiếu đúng tài liệu release và role assignment |
| CI nhận HTTP 2xx nhưng pipeline vẫn fail | API chỉ nhận yêu cầu launch, job/hậu kiểm thất bại | Poll/truy vấn Job ID và trạng thái cuối |
| Workflow có approval nhưng có thể bypass | Quyền sửa workflow, launch node trực tiếp, policy chưa chặt | Kiểm tra cách đi vòng gate và quyền trực tiếp template |
| Offboard nhưng schedule vẫn chạy | Schedule gắn service identity hoặc cấu hình chưa bàn giao | Kiểm tra owner, tokens, quyền runtime và lịch vận hành |

**Mẹo chẩn đoán:** luôn xác định **principal**, **role assignment**, **resource**, **action** và **cơ chế gọi** (UI/API/Schedule/Workflow). Sau đó phân biệt lỗi **quyền bên trong AWX/Controller** với lỗi **xác thực/quyền trên host đích** và lỗi **dependency trong EE**.

## 15. Tình huống thực tế: quyền Execute bị biến thành quyền quản production

Một doanh nghiệp có 60 Linux host và một số thiết bị mạng. Team `web-operators` được cấp Execute cho Job Template `Deploy Web`, có Machine Credential được phép `sudo` trên production. Để linh hoạt, template cho phép nhập tùy ý `extra_vars` và luôn chạy branch `main` của một Project.

Một operator không có quyền Edit template nhưng có thể push trực tiếp lên `main`. Họ thêm task ghi file cấu hình nhạy cảm, rồi launch template. Dù AWX/Controller không hiện mật khẩu SSH, job vẫn chạy với credential mạnh và thực hiện task mới. Đây là **lỗ hổng thiết kế tổng thể**, không chỉ là vấn đề màn hình cấp role.

### 15.1. Phân tích

| Thành phần | Vấn đề |
| --- | --- |
| Git | Cho push mã chưa review vào branch được chạy production |
| Project | Sync branch mutable mà không gắn commit đã duyệt |
| Job Template | Cho input linh hoạt hơn cần thiết |
| Credential | Quyền `sudo` rộng trên toàn bộ production |
| RBAC | Chỉ kiểm soát launch mà không xét tác động của mã được launch |
| Pipeline | Không có gate staging/post-check/approval độc lập |

### 15.2. Thiết kế cải tiến

1. Bảo vệ Git branch, bắt buộc PR/review, khóa revision thực thi production.
2. Chia Job Template theo mục đích: verify-only, staging apply, production apply; tách Inventory và Credential.
3. Chỉ cấp quyền Execute cho Team cần chạy **đúng template**; không cấp Edit Project, Inventory hoặc Workflow nếu không cần.
4. Giới hạn survey/prompt và kiểm tra biến Jinja2/đầu vào bằng `assert` hoặc argument specs phù hợp.
5. Giảm quyền Machine Credential trên host, dùng account chuyên trách và policy sudo/WinRM phù hợp.
6. Dùng staging validation, approval và canary/serial production; kiểm tra ứng dụng, trạng thái service và đường người dùng sau job.
7. Bật/thu thập audit về Project sync, role assignment, job launch, workflow approval và thay đổi các tài nguyên liên quan.

Kết quả mong muốn: operator vẫn thực hiện được **công việc hợp lệ**, nhưng không thể tự biến một template đã duyệt thành công cụ chạy mã tùy ý trên production.

## 16. Checklist thiết kế RBAC trước khi đưa vào sử dụng

### 16.1. Chính sách danh tính và nhóm

- Mỗi người có danh tính riêng, MFA/SSO theo chính sách.
- Team được đặt tên theo chức năng và môi trường; không dùng tài khoản admin chung.
- Có danh sách owner và người duyệt cho các Team/role quan trọng.
- Service accounts/tokens cho CI được tách khỏi tài khoản cá nhân.
- Có quy trình thu hồi quyền và chuyển giao lịch chạy.

### 16.2. Chính sách tài nguyên

- Project source/branch/revision được review, không bị thay tùy ý.
- Inventory staging/production tách rõ, cập nhật nguồn động được kiểm soát.
- Machine/Cloud/Vault Credentials được phân quyền riêng, không dùng chung bừa bãi.
- EE image có nguồn tin cậy và phiên bản/digest phù hợp môi trường.
- Job Templates có playbook, inventory, limit và input phù hợp trách nhiệm người Execute.
- Workflow và Approval được bảo vệ trước quyền sửa/bypass.
- Schedule và Webhook được coi là một đường launch thực sự, không phải cấu hình phụ vô hại.

### 16.3. Chính sách vận hành

- Người xem chỉ có quyền xem dữ liệu cần thiết và log được bảo vệ.
- Người chạy chỉ Execute công việc đã được chuẩn hóa.
- Resource admin chỉ quản trị trong scope được giao; platform admin được cấp hạn chế.
- Kiểm thử positive/negative permissions qua UI và API trong lab.
- Kiểm tra quyền hiệu lực khi user thuộc nhiều Team.
- Audit event/retention được cấu hình, có quy trình review quyền định kỳ.
- Khi có thay đổi role, token hoặc Git/EE, đánh giá lại rủi ro quyền thực thi.

## 17. Bài tập thực hành

1. **Vẽ mô hình RBAC.** Với hai Organization `Platform` và `Network`, tạo sơ đồ User, Team, Project, Inventory, Credential và Job Template. Vẽ đường cấp quyền Execute và Read theo tài nguyên.
2. **Xây ma trận quyền.** Cho bốn vai trò Viewer, Staging Operator, Production Operator và Resource Admin. Xác định ai có thể xem Job, launch staging, launch production, chỉnh Project, chỉnh Credential và gán role.
3. **Cấu hình lab.** Tạo một Job Template verify-only trên các host giả lập, cấp Viewer quyền Read và Operator quyền Execute. Đăng nhập bằng từng tài khoản và ghi lại kết quả positive/negative test.
4. **Kiểm tra quyền gián tiếp.** Tạo một user thuộc hai Team (một Team được Read, Team còn lại được Execute). Xác định **effective permissions** và giải thích tại sao kiểm tra chỉ một role là không đủ.
5. **Thử policy Git.** Giả lập người có Execute và quyền push vào một nhánh Project. Mô tả đường leo thang và đề xuất cách branch protection/commit pinning ngăn tác động.
6. **Kiểm tra survey.** Thiết kế một Job Template có biến `target_environment` và `dry_run`. Xác định input nào operator được phép thay và cách giới hạn/validate để không chạy sang production ngoài ý muốn.
7. **Thử API an toàn.** Dùng hai token test với quyền Read và Execute trên template verify-only; ghi nhận hành động được phép/bị từ chối tại API của đúng phiên bản.
8. **Onboarding/offboarding.** Viết checklist cấp và thu hồi quyền cho nhân sự chuyển từ staging sang production, gồm Team, role trực tiếp, API token, Schedule, Git, SSO và credential.
9. **Thiết kế workflow.** Vẽ `staging apply → verify → approval → production canary → post-check`. Chỉ ra ai được chạy, ai được duyệt và ai được sửa từng node.
10. **Kiểm tra bảo mật.** Xem một playbook giả định in nội dung `db_password` bằng `debug`; giải thích tại sao Viewer đọc log có thể lộ bí mật và đề xuất sửa đúng lớp.

## 18. Câu hỏi tự kiểm tra

**Hỏi:** Khác biệt quan trọng giữa Viewer và Operator là gì?

**Đáp:** Viewer chủ yếu xem dữ liệu/job trong phạm vi được cấp; Operator có thể **kích hoạt một Job Template** đã được cho phép. Quyền Execute có thể gây tác động thật trên managed node nên phải bảo vệ code, credential và input.

**Hỏi:** Được quyền Execute có đồng nghĩa biết mật khẩu Machine Credential không?

**Đáp:** Không nhất thiết. Nền tảng có thể sử dụng credential trong job mà không hiển thị plaintext. Tuy nhiên, nếu người đó có thể điều khiển mã/đầu vào nhạy cảm, họ có thể khai thác **khả năng** của credential, nên vẫn cần đặc quyền tối thiểu và kiểm soát SCM.

**Hỏi:** Một Resource Admin có phải là System Administrator không?

**Đáp:** Không mặc định. Resource Admin được cấp quyền trên tài nguyên hoặc scope cụ thể; System/Platform Administrator có quyền quản trị rộng hơn theo sản phẩm và phiên bản.

**Hỏi:** Tại sao thu hồi role trực tiếp của một user vẫn có thể chưa thu hồi hết quyền?

**Đáp:** User có thể được cấp quyền qua Team, Organization, role khác hoặc token/danh tính ngoài hệ thống. Phải đánh giá **quyền hiệu lực** và toàn bộ đường truy cập.

**Hỏi:** Khi job bị lỗi `permission denied` trên Linux host, có chắc phải cấp thêm role trong AWX/Controller?

**Đáp:** Không. Lỗi có thể nằm ở SSH user, `sudo/become`, file permission hoặc network trên managed node. Cần xác định lỗi ở lớp điều phối hay lớp thực thi trước khi điều chỉnh.

**Hỏi:** Một người chỉ có Execute nhưng được push mã lên Git branch của production có thể gây rủi ro gì?

**Đáp:** Họ có thể thay playbook mà template thực thi với credential mạnh, tạo đường leo thang quyền gián tiếp. Cần branch protection, review, khóa revision và giới hạn quyền người chạy.

**Hỏi:** Vì sao phải thử cả negative test qua API?

**Đáp:** Vì ẩn nút trên UI không chứng minh server từ chối hành động. API và các đường launch khác phải thực thi cùng chính sách RBAC; thử nghiệm có kiểm soát giúp phát hiện cấp quyền vượt phạm vi.

**Hỏi:** Workflow có approval node thì có thể bỏ qua kiểm soát phân vai không?

**Đáp:** Không. Phải kiểm tra quyền sửa workflow, quyền approve, khả năng launch trực tiếp job production và khả năng tự phê duyệt theo chính sách.

**Ghi nhớ:** RBAC trong AWX và Automation Controller phải được thiết kế theo **danh tính × hành động × tài nguyên × phạm vi**. **Viewer chỉ xem**, **Operator chỉ chạy job đã chuẩn hóa**, **Resource Admin quản trị trong scope**, còn **Platform Admin được cấp hạn chế**. Đừng đánh giá quyền ở giao diện đơn lẻ: hãy kiểm tra cả Git, Project, Inventory, Credential, EE, Workflow, API và quyền trên managed node; xác minh bằng các phép thử cho phép và từ chối trước khi đưa quyền vào vận hành production.
