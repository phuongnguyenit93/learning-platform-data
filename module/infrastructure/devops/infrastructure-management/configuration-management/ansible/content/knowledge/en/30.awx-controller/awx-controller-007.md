# Xây workflow với nhánh thành công, thất bại và phê duyệt

Một playbook Ansible có thể cấu hình máy chủ đúng cách, nhưng khi triển khai trên nhiều môi trường, người vận hành còn phải quyết định **bước nào được chạy tiếp khi thành công**, **bước nào phải dừng khi thất bại**, và **ai được quyền cho phép thay đổi production**. Đưa các quyết định đó vào một chuỗi lệnh shell rời rạc thường khó quan sát, khó giới hạn quyền và khó truy vết.

Trong **AWX** và **Ansible Automation Controller**, **Workflow Job Template** cho phép ghép nhiều Job Template và các nút phê duyệt thành một đồ thị thực thi. Các quan hệ giữa nút thể hiện điều kiện chuyển tiếp như **On Success**, **On Failure** hoặc **Always**. Nhờ đó, nhóm vận hành có thể xây quy trình từ kiểm tra inventory, chạy playbook, xác minh kết quả đến phê duyệt thay đổi và phản ứng khi xảy ra sự cố.

Bài thuộc chương **AWX và Controller** trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. Kiến thức inventory, kết nối SSH/WinRM, roles, collections, Vault, biến Jinja2 và chạy kiểm tra trước khi thay đổi đều được đưa vào thiết kế workflow vận hành hạ tầng nhất quán.

Sau bài học, bạn sẽ có thể:

1. Phân biệt **Workflow Job Template**, **Job Template**, **workflow node** và **approval node**.
2. Thiết kế luồng **staging → kiểm tra → phê duyệt → canary production → hậu kiểm → rollout**.
3. Dùng nhánh **thành công, thất bại và always** đúng mục đích, không vô tình bỏ qua lỗi.
4. Kiểm soát **người phê duyệt, credentials, inventory, Execution Environment, revision và host scope**.
5. Kiểm thử các trường hợp thành công, task lỗi, phê duyệt bị từ chối và hết hạn; theo dõi bằng chứng phục vụ rollback.

> **Lưu ý phiên bản:** Tên nút, nhãn thao tác và bố cục Workflow Visualizer có thể khác nhau giữa các bản AWX/Automation Controller. Các khái niệm và quy trình trong bài mang tính thiết kế; khi thao tác trên hệ thống thực tế phải đối chiếu giao diện và khả năng của phiên bản đang triển khai.

## 1. Workflow Job Template là gì?

**Job Template (JT)** xác định cách chạy một tác vụ Ansible cụ thể, ví dụ playbook nào trong project, inventory nào, Execution Environment nào, các credentials và một số giới hạn thực thi. Khi launch JT, Controller tạo **job** ghi lại kết quả của lượt chạy đó.

**Workflow Job Template (WJT)** xác định **quan hệ và điều kiện chạy giữa nhiều nút**. Một nút có thể tham chiếu đến Job Template, workflow khác hoặc bước phê duyệt, tùy khả năng của nền tảng và phiên bản. Khi launch WJT, Controller tạo một **workflow job** gồm các công việc con và trạng thái chuyển tiếp.

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Project** | Chứa playbook và nguồn Git | repo cấu hình Ansible |
| **Inventory** | Chọn host và nhóm | staging, production |
| **Credential** | Cấp quyền SSH, become, Vault hoặc API | machine credential của staging |
| **Execution Environment** | Image có ansible-core, collections, SDK | EE được kiểm thử |
| **Job Template** | Quy định một tác vụ cụ thể | preflight, deploy, verify |
| **Workflow Job Template** | Ghép các bước thành quy trình | phát hành ứng dụng |
| **Workflow node** | Một mắt xích trong đồ thị | job Deploy Canary |
| **Approval node** | Đợi người có quyền quyết định | Phê duyệt production |
| **Workflow job** | Một lần chạy của workflow | release run 1042 |

Workflow thường được biểu diễn như **đồ thị có hướng không chu trình** (*directed acyclic graph, DAG*). Một nút không chỉ có “bước kế tiếp”; nó có thể có nhiều nhánh, và các nhánh có thể diễn ra song song nếu thiết kế cho phép.

### Vì sao không dùng một Job Template rất dài?

Một playbook duy nhất với nhiều plays vẫn có thể triển khai theo từng bước. Tuy nhiên, khi cần ranh giới **quyền truy cập**, **môi trường**, **người phê duyệt**, **retry** và **dấu vết riêng cho từng bước**, workflow thường phù hợp hơn:

- JT staging dùng inventory/credentials staging; JT production dùng inventory/credentials production.
- Kiểm tra staging thất bại thì workflow không chuyển sang phê duyệt production.
- Người phê duyệt có thể xem kết quả trước khi cho phép công việc production chạy.
- Kết quả từng node hiển thị và lưu riêng, giúp tìm điểm lỗi nhanh hơn.
- Một nhánh lỗi có thể chạy job thông báo hoặc thu thập bằng chứng mà không tự ý chỉnh sửa host.

Workflow **không thay thế** chất lượng của playbook: task vẫn cần idempotent, biến có kiểm soát, secrets được bảo vệ và hậu kiểm thực tế.

## 2. Ba loại quan hệ chuyển tiếp: Success, Failure, Always

Đây là khái niệm quan trọng nhất khi thiết kế đồ thị.

| Loại quan hệ | Khi nào nhánh có thể được kích hoạt? | Trường hợp sử dụng |
| --- | --- | --- |
| **On Success** | Nút nguồn hoàn thành với trạng thái thành công | Chạy verify sau deploy, mở approval sau staging đạt |
| **On Failure** | Nút nguồn thất bại | Ghi nhận lỗi, thông báo, chuyển sang triage |
| **Always** | Nút nguồn kết thúc theo điều kiện luôn chạy, bất kể thành công/thất bại theo cơ chế workflow | Thu thập metadata hoặc thông báo kết thúc của nút nguồn |

Hãy hiểu các liên kết là **điều kiện từ nút nguồn**, không phải điều kiện đánh giá tùy ý mọi biến. Một task trong playbook có **failed_when**, **assert**, **ignore_errors** hoặc **rescue** có thể ảnh hưởng trạng thái job cuối cùng. Nếu playbook xử lý lỗi rồi trả trạng thái success, liên kết **On Failure** của workflow có thể **không** được kích hoạt dù một task từng gặp lỗi.

### Ví dụ nhỏ

~~~mermaid
flowchart TD
    A[Preflight production] -->|On Success| B[Deploy canary]
    A -->|On Failure| C[Ghi nhận và báo lỗi]
    B -->|On Success| D[Verify canary]
    B -->|On Failure| C
    D -->|On Success| E[Tiếp tục rollout]
    D -->|On Failure| C
~~~

Bước **Preflight** cần thật sự thất bại khi điều kiện an toàn không đạt. Nếu đặt **ignore_errors: true** tại phép kiểm tra bắt buộc rồi để job thành công, workflow có thể đi tiếp đến deploy không mong muốn.

### Nhánh Always không có nghĩa “finally sau toàn bộ workflow”

Ví dụ từ nút **Deploy Canary** nối cả **On Success → Verify Canary** và **Always → Notify**: khi Deploy Canary kết thúc, hai nhánh có thể đủ điều kiện bắt đầu mà **không chờ nhau**. Thông báo trên nhánh Always khi ấy chỉ phản ánh **nút Deploy Canary đã kết thúc**, không thể kết luận rằng **Verify Canary đã hoàn tất**.

Nếu muốn thông báo **kết quả cuối của toàn workflow**, dùng cơ chế notification phù hợp của workflow hoặc thiết kế điểm tổng hợp trạng thái rõ ràng; không coi một nhánh Always từ nút đầu là hành vi *finally* sau mọi bước.

## 3. Nút phê duyệt: một cổng điều khiển thực sự

**Approval node** khiến workflow tạm chờ quyết định của người có quyền trong khoảng thời gian được cấu hình. Một số trạng thái cần phân biệt:

- **Approved:** nút phê duyệt được chấp nhận; luồng đi tiếp qua nhánh thành công thích hợp.
- **Denied:** đề xuất không được duyệt; không được tự chuyển sang production.
- **Timed out / expired:** không có quyết định trước thời hạn; phải coi là **chưa có phê duyệt** và giữ nguyên chính sách không triển khai.
- **Canceled:** workflow hoặc bước bị hủy; không coi là phê duyệt ngầm.

Những trạng thái bị từ chối/hết hạn phải được xử lý theo cơ chế chuyển tiếp thực tế của phiên bản Controller. Ở mức thiết kế, **deny, timeout và cancel đều không cho phép bước production**.

### Phê duyệt khác xác nhận tự động

Một Approval node trả lời câu hỏi **“người được ủy quyền có chấp nhận thay đổi này không?”**, không thay thế những phép kiểm tra như:

- Đúng inventory, host scope và giá trị biến hiệu lực.
- Đúng bản release/commit cấu hình đã được review.
- Staging đã triển khai và hậu kiểm thành công.
- Kế hoạch rollback và điều kiện bảo vệ production đầy đủ.
- Runner production có đúng credentials và Execution Environment.

Ngược lại, khi toàn bộ preflight và test đều đạt, hệ thống vẫn có thể cần phê duyệt vì rủi ro kinh doanh hoặc thay đổi theo lịch vận hành.

### Thời hạn và người duyệt

Cổng production nên có **timeout** hoặc quy định hết hiệu lực phù hợp với quy trình thay đổi. Nếu thời gian chờ quá lâu, inventory, release hoặc trạng thái hạ tầng có thể đã thay đổi; do đó **preflight production phải được thực hiện lại sau khi phê duyệt**, sát thời điểm apply.

Quyền phê duyệt nên được cấp riêng cho nhóm chịu trách nhiệm production, không đồng nhất với quyền sửa playbook hoặc quyền launch mọi Job Template.

## 4. Kịch bản xuyên suốt: phát hành ứng dụng qua AWX

Giả sử ứng dụng **example-app** chạy trên hai môi trường **staging** và **production**. Production có nhóm **canary** nhỏ và nhóm **regular** còn lại. Mỗi lần phát hành cần đi qua:

1. **Preflight Staging:** kiểm tra biến, host, dependency.
2. **Deploy Staging:** áp dụng cấu hình mới.
3. **Verify Staging:** dịch vụ và endpoint trả đúng release.
4. **Approval Production:** người có quyền duyệt sau khi xem bằng chứng staging.
5. **Preflight Production:** xác minh lại inventory, biến, revision, giới hạn host.
6. **Deploy Canary:** thay đổi nhóm nhỏ.
7. **Verify Canary:** kiểm tra trạng thái ứng dụng trên host canary.
8. **Deploy Remaining:** triển khai phần còn lại nếu canary đạt.
9. **Verify Production:** xác nhận toàn bộ nhóm production và lưu dấu vết.
10. **Failure Handling:** ghi nhận kết quả, gửi thông báo hoặc điều tra; **không tự chạy rollback chỉ vì job thất bại**.

~~~mermaid
flowchart TD
    A[Preflight staging] -->|Success| B[Deploy staging]
    A -->|Failure| F[Failure report]
    B -->|Success| C[Verify staging]
    B -->|Failure| F
    C -->|Success| D{Approval production}
    C -->|Failure| F
    D -->|Approved / Success| E[Preflight production]
    D -->|Denied / Timeout| F
    E -->|Success| G[Deploy canary]
    E -->|Failure| F
    G -->|Success| H[Verify canary]
    G -->|Failure| F
    H -->|Success| I[Deploy remaining]
    H -->|Failure| F
    I -->|Success| J[Verify production]
    I -->|Failure| F
    J -->|Failure| F
    J -->|Success| K[Record success]
~~~

Đây là **thiết kế logic**, không phải bảo đảm rằng mọi trạng thái nút và merge/convergence của mọi phiên bản Controller hoạt động giống hệt sơ đồ. Khi dựng trên giao diện, phải xác nhận các nút thực sự liên kết đúng loại và cách xử lý **Denied/Timed Out** phù hợp với bản đang dùng.

**Điểm an toàn:** chỉ có **Success** của Verify Canary mới dẫn tới Deploy Remaining; nhánh lỗi chỉ đi về báo cáo/triage, không được kết nối sang rollout production.

## 5. Chuẩn bị các Job Template trước khi vẽ workflow

Không nên vẽ workflow trước khi xác định rõ **hợp đồng đầu vào và đầu ra của từng Job Template**. Dùng bảng thiết kế:

| JT | Inventory | Playbook | Credential | Tiêu chí PASS |
| --- | --- | --- | --- | --- |
| **JT-Preflight-Staging** | staging | preflight.yml | quyền đọc staging | Biến/schema/phạm vi hợp lệ |
| **JT-Deploy-Staging** | staging | deploy.yml | quyền ghi staging | Task triển khai hoàn tất |
| **JT-Verify-Staging** | staging | verify.yml | quyền đọc staging | Health, release và config đạt |
| **JT-Preflight-Prod** | production | preflight.yml | quyền đọc production | Inventory/revision/biến đúng |
| **JT-Deploy-Canary** | production | deploy.yml | quyền ghi production | Chỉ host canary thay đổi |
| **JT-Verify-Canary** | production | verify.yml | quyền đọc production | Canary healthy, đúng release |
| **JT-Deploy-Remaining** | production | deploy.yml | quyền ghi production | Chỉ nhóm remaining thay đổi |
| **JT-Verify-Prod** | production | verify.yml | quyền đọc production | Mọi host thuộc phạm vi PASS |
| **JT-Failure-Report** | phạm vi control/reporting | report_failure.yml | quyền báo cáo tối thiểu | Bằng chứng lỗi được ghi nhận |
| **JT-Record-Success** | phạm vi control/reporting | report_success.yml | quyền báo cáo tối thiểu | Manifest được lưu sau verify |

Tên JT chỉ là ví dụ; phải tạo tương ứng trong AWX. Những playbook như **report_failure.yml** chỉ mang tính minh họa cho hệ thống báo cáo nội bộ; không nhất thiết phải dùng một JT riêng nếu cơ chế notifications/monitoring sẵn có đã đủ.

### Mỗi JT cần cấu hình gì?

Kiểm tra ít nhất:

- **Project:** repository hoặc SCM project được kiểm soát.
- **Playbook:** đường dẫn thật trong project.
- **Inventory:** đúng môi trường; không để dễ chọn nhầm khi launch.
- **Execution Environment:** image đã pin và thử với ansible-core/collections/SDK cần thiết.
- **Credentials:** máy chủ, Vault, cloud hoặc dịch vụ tương ứng với phạm vi công việc.
- **Instance group/runner:** đủ kết nối nhưng hạn chế network và quyền.
- **Limit/Tags/Variables:** được cố định hoặc kiểm soát nếu cho phép prompt at launch.
- **Job slicing/concurrency:** tránh áp dụng không mong muốn lên nhiều host hoặc chạy đè hai deployment.

Với **JT-Deploy-Canary**, nên cố định **limit** vào nhóm canary và kiểm chứng nhóm đó có trong inventory. Với **JT-Deploy-Remaining**, cố định nhóm còn lại. Nếu bật **Prompt on Launch** cho Limit hoặc Inventory, phải có chính sách kiểm tra đầu vào, vì một lựa chọn ngoài ý muốn có thể vượt phạm vi của workflow.

## 6. Playbook preflight phải thực sự chặn cấu hình sai

Một preflight đáng tin cậy cần có **task assert** trả trạng thái FAILED khi điều kiện bắt buộc không đạt. Ví dụ **preflight.yml** dùng biến môi trường trong inventory và mục tiêu phát hành được cấp từ nguồn đã duyệt:

~~~yaml
---
- name: Kiểm tra điều kiện trước triển khai
  hosts: app
  gather_facts: false

  tasks:
    - name: Xác thực môi trường và schema
      ansible.builtin.assert:
        that:
          - deploy_environment is defined
          - expected_environment is defined
          - deploy_environment == expected_environment
          - app_port is defined
          - app_port is integer
          - app_port >= 1
          - app_port <= 65535
          - app_tls_enabled is boolean
        fail_msg: >-
          Inventory hoặc biến của {{ inventory_hostname }}
          không đáp ứng điều kiện môi trường.

    - name: Xác nhận release ID có mặt
      ansible.builtin.assert:
        that:
          - requested_release is defined
          - requested_release is string
          - requested_release | length > 0
        fail_msg: Chưa nhận release ID hợp lệ.
~~~

Trong ví dụ:

- **deploy_environment** là định danh môi trường đến từ inventory được review.
- **expected_environment** là mục tiêu được nguồn launch/workflow cấp riêng, ví dụ **staging** hoặc **production**.
- **requested_release** là version/digest của bản phát hành đã được phê duyệt, không được tự lấy từ kết quả health khi kiểm tra.

Không tạo expected_environment bằng chính deploy_environment; như vậy một inventory chọn nhầm môi trường vẫn có thể PASS. Trong production nên bổ sung kiểm tra host list, allowlist, secret source, quyền cần thiết và các biến Jinja2/role quan trọng ngay trước tác động.

**Vấn đề về scope:** một JT preflight độc lập có thể không thấy những **vars_files, role vars, include_vars hoặc set_fact** chỉ phát sinh trong JT deploy. Với các giá trị tối quan trọng, đặt assert trong chính playbook/role triển khai ở vị trí sau khi nạp nguồn biến và trước task thay đổi, hoặc bảo đảm hai JT có cùng hợp đồng biến và nguồn dữ liệu.

## 7. Hậu kiểm phải kiểm tra trạng thái thực, không chỉ recap

**JT-Deploy** trả Success thường có nghĩa các task Ansible hoàn thành theo cách playbook định nghĩa. Nó **không chứng minh** ứng dụng đã sẵn sàng, đang chạy đúng release hoặc có cấu hình đúng. Vì vậy, nối **Deploy → On Success → Verify**.

Giả định ứng dụng **example-app** chạy qua systemd và có HTTP endpoint **/ready** trả JSON:

~~~json
{
  "status": "ok",
  "version": "1.8.3"
}
~~~

Ví dụ **verify.yml**:

~~~yaml
---
- name: Xác nhận ứng dụng sau triển khai
  hosts: app
  gather_facts: false
  become: true

  tasks:
    - name: Đọc trạng thái dịch vụ
      ansible.builtin.service_facts:

    - name: Dịch vụ phải đang chạy
      ansible.builtin.assert:
        that:
          - "'example-app.service' in ansible_facts.services"
          - "ansible_facts.services['example-app.service'].state == 'running'"
        fail_msg: example-app.service không running.

    - name: Chờ endpoint readiness đạt
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ app_port }}/ready"
        method: GET
        status_code: 200
        return_content: true
        timeout: 5
      register: ready_result
      until: ready_result.status | default(0) == 200
      retries: 10
      delay: 3
      changed_when: false

    - name: Kiểm tra nội dung readiness và phiên bản
      ansible.builtin.assert:
        that:
          - ready_result.json is defined
          - ready_result.json.status | default('') == 'ok'
          - ready_result.json.version | default('') == requested_release
        fail_msg: Ứng dụng chưa healthy hoặc đang chạy sai release.
~~~

Điều kiện này chỉ phù hợp khi ứng dụng cung cấp đúng endpoint và JSON giả định. Nếu ứng dụng không có endpoint version, cần nguồn quan sát khác như package version hoặc artifact/image digest.

**Kết quả mong đợi:** khi dịch vụ không chạy, endpoint không phản hồi, JSON sai hoặc version không khớp, JT Verify phải FAILED. Workflow vì vậy **không kích hoạt On Success** sang bước rollout tiếp theo.

Để kiểm tra cấu hình chi tiết, có thể bổ sung **ansible.builtin.stat** lấy SHA-256 của file sau render và so với baseline theo host. Commit Git của playbook **không đồng nghĩa** checksum cấu hình trên host: template Jinja2 có thể render khác nhau từ group_vars, host_vars, Vault và facts.

**An toàn:** endpoint chung sau load balancer có thể trả 200 từ host khác. Khi xác nhận canary, nên kiểm tra trực tiếp đúng host đã thay đổi và bổ sung smoke test qua đường người dùng nếu cần.

## 8. Tạo Workflow Job Template trong giao diện

Trình tự thiết kế qua UI, với tên menu có thể khác giữa các phiên bản:

1. **Chuẩn bị tài nguyên:** Project, Inventories, Credentials, Execution Environments và các Job Templates đã tạo, thử chạy riêng ở môi trường không nhạy cảm.
2. **Tạo workflow:** vào khu vực **Templates**, chọn tạo **Workflow Job Template**, đặt tên như **WF-App-Release** và cấu hình các thuộc tính cho phép (organization, survey, notification, options).
3. **Mở Workflow Visualizer:** thêm node gốc **JT-Preflight-Staging**. Xác nhận đây là **root node** mà workflow sẽ khởi động.
4. **Thêm nhánh thành công:** từ Preflight Staging thêm node **JT-Deploy-Staging** bằng liên kết **On Success**, rồi **JT-Verify-Staging** bằng **On Success**.
5. **Thêm approval:** nối **Verify Staging — On Success → Approval Production**. Cấu hình mô tả quyết định, người/nhóm có quyền và thời hạn phù hợp với phiên bản Controller.
6. **Nối phần production:** từ nhánh được phê duyệt nối tới **JT-Preflight-Prod**, rồi **JT-Deploy-Canary**, **JT-Verify-Canary**, **JT-Deploy-Remaining**, **JT-Verify-Prod**, cuối cùng **JT-Record-Success**; các liên kết nghiệp vụ này là **On Success**.
7. **Thêm nhánh lỗi:** tại những node quan trọng, dùng **On Failure** dẫn tới bước thông báo/triage hoặc xử lý được phép. Với approval, kiểm tra hành vi và liên kết của nhánh không được phê duyệt theo phiên bản.
8. **Lưu đồ thị và kiểm tra lại:** xem từng cạnh, JT, inventory, credential, limit và quyền người chạy trước khi thử workflow.

Không phải hệ thống nào cũng cho phép mọi loại node/relationship/permission giống nhau. Khi một lựa chọn không xuất hiện trong UI, **không suy diễn rằng chỉ cần đặt tên một node là sẽ tạo được điều kiện đó**; cần xác minh tính năng thực của bản AWX/Controller đang dùng.

### Quy tắc đặt tên

Tên node nên phản ánh rõ tác động và phạm vi:

| Tên rõ nghĩa | Tên dễ gây nhầm lẫn |
| --- | --- |
| **Prod / Preflight / Read-only** | Check |
| **Prod / Canary / Apply** | Run Playbook |
| **Prod / Canary / Verify** | Test |
| **Prod / Approval / Owner** | Continue |
| **Failure / Triage / No auto-rollback** | Fix |
| **Prod / Remaining / Apply** | Deploy All |

Tên node không phải biện pháp bảo mật, nhưng giúp người phê duyệt nhanh chóng nhìn ra một nút sắp **đọc**, **ghi**, **xóa** hoặc **phê duyệt** điều gì.

## 9. Thiết kế nhánh lỗi mà không “nuốt” kết quả FAILED

Một sai lầm phổ biến là thêm **JT-Notify-Failure** vào nhánh Failure rồi thấy job thông báo thành công, sau đó **giả định toàn workflow đã được phục hồi**. Thực tế, thông báo đã gửi thành công **không đồng nghĩa** hạ tầng đã hoạt động trở lại.

Hãy phân biệt ba nhóm hành động:

| Nhóm | Mục đích | Có tự làm production an toàn hơn không? |
| --- | --- | --- |
| **Thông báo** | Gửi cảnh báo và link job | Không |
| **Chẩn đoán/thu thập bằng chứng** | Ghi lỗi, kiểm tra host, lưu log được lọc | Có thêm thông tin, nhưng chưa sửa trạng thái |
| **Rollback/remediation** | Khôi phục cấu hình/phiên bản theo quy trình | Có thể sửa trạng thái, nhưng cũng có rủi ro mới |

Nhánh On Failure nên ít nhất:

- Xác định **nút nào** thất bại và **host nào** ảnh hưởng.
- Lưu **workflow job ID, job ID, commit SHA, inventory, release, kết quả verification**.
- Không in mật khẩu Vault, SSH key hoặc thông tin nhạy cảm trong output.
- Báo người chịu trách nhiệm và **dừng bước production tiếp theo**.
- Quy định rõ liệu phải xin phê duyệt rollback hay có cơ chế rollback tự động đã được kiểm thử.

### Tại sao không tự động rollback mọi lỗi?

Một task xác nhận thất bại có thể do network tạm thời, nhưng cũng có thể do migration database đã thay đổi cấu trúc dữ liệu. **Đẩy code cũ trở lại** chưa chắc tương thích với schema mới. Ngoài ra, một job rollback cũng có thể không kết nối được đến host do thay đổi firewall/SSH.

Nếu triển khai tự động rollback, cần có **điều kiện kích hoạt, phạm vi, giới hạn retry, trạng thái trước đã biết tốt và bước verify sau rollback**. Không để nhánh rollback mặc định kích hoạt từ mọi Failure chỉ nhằm làm workflow “có xử lý lỗi”.

### Đọc trạng thái toàn workflow thế nào?

Kết quả cuối của workflow và các node có thể phụ thuộc vào **đồ thị, loại cạnh và cách hội tụ (convergence)**. Một nhánh lỗi có job báo cáo thành công không bảo đảm toàn bộ deployment thành công; ngược lại, sự tồn tại của một node lỗi không nên bị bỏ qua chỉ vì giao diện hiển thị node khác màu xanh.

Trong kiểm toán, **luôn xem chi tiết các node thuộc đường triển khai chính và các điều kiện chấp nhận**, thay vì suy luận từ duy nhất một biểu tượng của workflow. Bản AWX/Controller cụ thể phải được thử để xác định trạng thái tổng cuối của thiết kế.

## 10. Nhánh song song, hội tụ và Always: những bẫy thứ tự

AWX/Controller cho phép đồ thị không chỉ là chuỗi tuyến tính. Điều này hữu ích khi phải kiểm tra nhiều phần độc lập, nhưng có rủi ro nếu không hiểu điểm hội tụ.

### Ví dụ kiểm tra song song

~~~mermaid
flowchart TD
    A[Deploy staging] -->|Success| B[Verify HTTP]
    A -->|Success| C[Verify database integration]
    B --> D{Convergence}
    C --> D
    D --> E[Approval production]
~~~

Câu hỏi bắt buộc: **E chỉ được kích hoạt khi cả B và C đạt, hay khi một nhánh đã đạt?** Những phiên bản/tùy chọn node khác nhau có thể cung cấp cơ chế hội tụ **All** hoặc **Any**. Với gate production, nguyên tắc bảo thủ là **chỉ chấp nhận khi tất cả phép kiểm tra bắt buộc đã hoàn tất và PASS**.

Khi dùng một nút nhận nhiều cạnh đầu vào, phải kiểm tra lại **convergence setting** và trạng thái workflow trong lab. Không suy diễn rằng một đường vẽ chụm trên sơ đồ đồng nghĩa với chờ mọi parent.

### “Always” từ nhiều parent không tự tạo hàng rào đồng bộ

Một node nhận nhánh Always có thể được kích hoạt theo logic phụ thuộc của đồ thị mà không đáp ứng giả định “tất cả nhánh trước đã xong”. Nếu cần **finalize** theo trạng thái toàn workflow, cân nhắc:

- Dùng **workflow-level notifications** cho các trạng thái kết thúc được nền tảng hỗ trợ.
- Dùng một node tổng hợp có điều kiện hội tụ rõ ràng và **tự xác minh** kết quả của mọi bước bắt buộc.
- Đọc kết quả của từng child job qua API/monitoring đã được cấp quyền nếu cần báo cáo tổng hợp chính xác.
- Tránh ghép dữ liệu kết quả từ các job chạy song song mà không có quy tắc giải quyết xung đột.

**Khuyến nghị cho người mới:** với đường triển khai production, ưu tiên một chuỗi kiểm tra tuyến tính, rõ ràng. Chỉ dùng song song khi thật sự cần và có test cho convergence.

## 11. Truyền biến, survey và artifact giữa các node

Workflow cần biết **release nào** đang được triển khai. Có nhiều nguồn dữ liệu:

- Các biến từ inventory/group_vars/host_vars.
- Extra vars của Job Template.
- Biến được đưa vào lúc launch workflow thông qua **survey** hoặc tham số được cho phép.
- Dữ liệu được một job trước đó xuất ra để các node sau sử dụng, trong khả năng hỗ trợ của AWX/Controller.

Một cách thông dụng để truyền **metadata không nhạy cảm** từ playbook là dùng **ansible.builtin.set_stats** với dữ liệu workflow có thể lưu dưới dạng job artifacts:

~~~yaml
- name: Công bố metadata của bản phát hành
  ansible.builtin.set_stats:
    data:
      verified_release: "{{ requested_release }}"
      verified_environment: "{{ deploy_environment }}"
    per_host: false
    aggregate: false
~~~

Các giá trị từ **set_stats** có thể được Controller sử dụng làm **artifacts** và chuyển tiếp theo các nhánh workflow theo khả năng của phiên bản đang dùng. Tuy nhiên, **không giả định mọi biến hoặc mọi kết quả register tự động được truyền sang Job Template khác**. Phải kiểm tra cách Controller hợp nhất workflow extra vars, artifacts, survey và các nguồn trùng khóa trên phiên bản thực tế.

### Quy tắc đặt biến

| Loại biến | Nguồn nên dùng | Ví dụ |
| --- | --- | --- |
| Target environment | Cấu hình workflow/JT đã được duyệt | production |
| Host scope | Inventory và Limit cố định hoặc được kiểm soát | app_canary |
| Release ID | Artifact/build metadata được phê duyệt | 1.8.3 |
| Config revision | Project SCM revision hoặc manifest được chốt | Git SHA |
| Metadata kết quả test | set_stats hoặc hệ thống báo cáo | verified_release |
| Mật khẩu/token | Credential manager/Vault | Không đưa vào survey hoặc set_stats |

Biến **requested_release** là metadata có thể truyền qua survey, nhưng không nên cho phép người launch nhập tùy ý một version chưa được phát hành. Cần đối chiếu nó với artifact/commit được phê duyệt.

**Không dùng set_stats để chia sẻ secret.** Artifacts có thể xuất hiện trong dữ liệu job, API, log hoặc các node tiếp theo. Credential nhạy cảm phải được cấp theo từng Job Template và phạm vi môi trường.

### Biến ghi đè có thể phá vỡ một cổng kiểm tra

Giả sử inventory production khai báo **deploy_environment: production**, nhưng user được quyền nhập **deploy_environment** qua survey với giá trị khác. Cần kiểm tra **variable precedence**, giới hạn biến có thể nhập và đặt một nguồn kỳ vọng độc lập. Nếu cả **expected_environment** và **deploy_environment** đều do cùng người nhập và không được xác minh, assert đơn giản có thể PASS sai.

## 12. Phân quyền: ai được tạo, launch, approve và xem kết quả?

AWX/Controller cung cấp khả năng quản lý users, teams, organizations và quyền trên những tài nguyên như inventory, credentials, Job Template và workflow. Cấu hình RBAC cụ thể phụ thuộc phiên bản và mô hình tổ chức, nhưng nguyên tắc cần giữ là **least privilege**.

| Vai trò vận hành | Quyền cần thiết | Không nên cấp mặc định |
| --- | --- | --- |
| Developer | Xem/test playbook và workflow lab, mở PR | Quản lý credentials production |
| Release operator | Launch workflow được ủy quyền, xem tiến độ | Sửa mọi Project hoặc secret |
| Production approver | Quyền thực hiện approval theo policy | Tùy ý sửa playbook, tự cấp credential |
| Platform admin | Quản trị controller/EE/credentials có kiểm toán | Dùng admin cho mọi lượt deployment thường ngày |
| Auditor | Xem metadata, kết quả, lịch sử phù hợp | Giải mã Vault hoặc lấy SSH key |

**Nút approval không tự bảo vệ được một JT production đang cho phép người khác launch trực tiếp.** Phải rà soát quyền launch của **JT-Deploy-Canary**, **JT-Deploy-Remaining**, quyền sửa workflow, credentials và inventory. Nếu một operator có thể bỏ qua Approval bằng cách chạy JT production trực tiếp, workflow không còn là cổng bắt buộc.

Các biện pháp hữu ích:

- Chỉ cấp quyền sửa workflow cho nhóm quản trị quy trình.
- Cấu hình nhóm được phép approve theo trách nhiệm production.
- Dùng credential staging và production riêng, không tái sử dụng tài khoản có quyền quá rộng.
- Giới hạn host group và các prompts như Inventory, Credentials, Limit, Job Tags, Variables.
- Lưu audit trail về ai đã launch, ai approve/deny, khi nào và cho revision nào.
- Áp dụng quy tắc review cho Project SCM, roles, playbooks và Execution Environment.
- Không tự suy ra quyền của Controller có thể thay thế IAM/SSH/sudo/RBAC ở hệ thống đích; phải kiểm soát cả hai lớp.

### Phê duyệt không nên trở thành hình thức

Thông tin hiển thị trước khi approve nên có:

- PR/change request và mục tiêu nghiệp vụ.
- **Project SCM commit** hoặc release manifest không thể thay đổi trong lúc duyệt.
- Inventory, host list dự kiến, canary/remaining group.
- Kết quả staging và preflight, kế hoạch check/diff an toàn.
- Credential/Execution Environment được sử dụng ở mức ID/nguồn, không hiển thị secret.
- Kế hoạch rollback và người trực sự cố.

Nếu bằng chứng này đã cũ, cần chạy lại những kiểm tra dễ bị drift sau approval trước khi apply.

## 13. Notifications, quan sát workflow và lưu bằng chứng

Một workflow chỉ hữu ích nếu người vận hành tìm được **node đang chạy**, **node lỗi**, **lý do**, và **job nào đã thực sự tác động lên host**.

Trong giao diện AWX/Controller, nên kiểm tra:

- **Workflow job status:** tổng quan lượt chạy.
- **Graph/Visualizer runtime:** node nào success, failed, canceled, skipped hoặc waiting for approval.
- **Child job details:** stdout đã lọc, task/module, host, changed/failed/unreachable.
- **Job events:** lỗi cụ thể, host bị ảnh hưởng, timestamp.
- **Approval event:** người quyết định, thời điểm và trạng thái.
- **Notifications:** cảnh báo khi workflow/job kết thúc theo trạng thái được cấu hình.

### Bản ghi tối thiểu của một đợt rollout

| Trường | Giá trị cần ghi |
| --- | --- |
| Workflow job ID | Định danh lượt chạy |
| Project revision | Commit được dùng bởi các node quan trọng |
| Inventory/revision | Danh sách host và nguồn biến |
| Execution Environment | Image/version hoặc digest được thử |
| Requested release | Version hoặc artifact digest đã phê duyệt |
| Approval | Người duyệt, trạng thái, thời điểm |
| Host scope | Canary và remaining |
| Post-check | Health, version, checksum cấu hình |
| Failure handling | Node lỗi, triage/rollback status |
| Final decision | Passed / failed / canceled / manual intervention |

Không nên lưu **Vault password**, SSH key, token, hoặc output chứa cấu hình nhạy cảm trong file manifest hoặc thông báo. Các artifact và lịch sử job cần có retention và quyền truy cập phù hợp với chính sách của tổ chức.

### Cơ chế thông báo không thay thế giám sát

Một node **JT-Notify-Failure** có thể không chạy nếu Controller hoặc đường truyền thông báo bị lỗi. Với môi trường quan trọng, nên có thêm giám sát ngoài luồng cho tình trạng controller, runner, workflow bị treo hoặc approval chờ quá lâu. Không coi “không nhận thông báo lỗi” là bằng chứng deployment thành công.

## 14. Kiểm thử đồ thị trong lab trước khi đưa vào production

Không nên thử workflow lỗi lần đầu trên production. Tạo một workflow lab dùng **Job Templates giả lập**, không kết nối hạ tầng thật, để kiểm tra các đường chuyển tiếp.

### 14.1. Node mô phỏng success

Một playbook chỉ kiểm tra điều kiện vô hại:

~~~yaml
---
- name: Giả lập một node thành công
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Xác nhận lab đang chạy
      ansible.builtin.assert:
        that:
          - lab_mode | default(false) | bool
        fail_msg: Chỉ chạy workflow test khi lab_mode=true.
~~~

### 14.2. Node mô phỏng failure

~~~yaml
---
- name: Giả lập một node thất bại có kiểm soát
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Chủ động thất bại
      ansible.builtin.fail:
        msg: SIMULATED_FAILURE_ONLY
~~~

Đây là mã thử nghiệm có chủ đích; không đưa JT này vào workflow triển khai production.

### 14.3. Ma trận kiểm thử

| Tình huống | Kết quả mong đợi | Điều cần xác nhận trong UI |
| --- | --- | --- |
| Preflight PASS | Deploy lab được kích hoạt | Chỉ nhánh Success chạy |
| Preflight FAIL | Deploy lab không được kích hoạt | Nhánh Failure chạy, rollout dừng |
| Deploy PASS, Verify FAIL | Không sang bước tiếp | Verify FAILED và có báo cáo lỗi |
| Approval APPROVED | Bước được bảo vệ mới được phép chạy | Có dấu vết người duyệt |
| Approval DENIED | Không chạy production | Hành vi nhánh từ chối đúng chính sách |
| Approval TIMEOUT | Không tự approve | Trạng thái chờ/hết hạn được xử lý |
| Always link từ một node | Có thể chạy khi node nguồn hoàn tất | Không nhầm với chờ toàn bộ workflow |
| Có hai parent | Convergence đúng All/Any theo thiết kế | Không mở bước quan trọng quá sớm |
| Failure handler PASS | Không giả định rollout đã PASS | Trạng thái tổng/child jobs được đối chiếu |
| Canceled workflow | Không còn apply job tiếp tục ngoài dự kiến | Rà cơ chế hủy và job đã bắt đầu |

**Chỉ khi các nhánh đã được quan sát như mong đợi** mới áp dụng thiết kế vào workflow production. Việc kiểm thử một đồ thị lab cũng giúp kiểm tra sự khác biệt của phiên bản AWX/Controller về approval, convergence và kết quả cuối.

## 15. Các lỗi thiết kế thường gặp

| Sai sót | Rủi ro | Cách khắc phục |
| --- | --- | --- |
| Nối Deploy Remaining trực tiếp từ Deploy Canary Success | Canary chưa được hậu kiểm đã rollout tiếp | Nối qua Verify Canary Success |
| Nối production từ nhánh Always | Chạy dù staging/preflight lỗi | Dùng Success của gate bắt buộc |
| Approval đặt sau Deploy Production | Phê duyệt không còn chặn thay đổi | Đặt trước mọi job ghi production |
| Không cấu hình quyền approver | Người không đúng trách nhiệm có thể approve | Rà RBAC, policy và lịch sử quyết định |
| Ai cũng có thể launch JT production trực tiếp | Bỏ qua workflow approval | Giới hạn quyền launch ở cấp JT và workflow |
| Failure handler Success được xem là deployment Success | Che lỗi của node chính | Tách trạng thái thông báo khỏi trạng thái hạ tầng |
| Không chốt project revision | Node dùng source khác nhau | Pin và kiểm tra SCM revision/release |
| JT canary không cố định Limit | Có thể tác động toàn bộ production | Khóa host scope và kiểm tra list-hosts |
| Survey cho nhập arbitrary extra vars | Ghi đè biến/chính sách quan trọng | Giới hạn survey và xác minh ở preflight |
| Dùng chung credential staging/prod | Phá ranh giới quyền môi trường | Tách credentials, inventory và runner |
| Song song nhưng không kiểm tra convergence | Approval có thể được mở sớm | Chọn All/Any có chủ đích, test lab |
| Approval chờ lâu rồi deploy với preflight cũ | Inventory/secret đã drift | Chạy lại production preflight sau approval |
| Retry không giới hạn, ignore_errors ở gate | Lỗi bị che hoặc rollout treo | Giữ FAIL rõ và retry có giới hạn |
| Job stdout chứa secret | Rò rỉ thông tin qua Controller | no_log, Vault, quyền đọc job events |
| Tự rollback mọi failure | Có thể phá dữ liệu/stateful service | Thiết kế rollback có điều kiện và hậu kiểm |
| Chỉ nhìn màu node cuối | Bỏ qua child job/host lỗi | Xem chi tiết graph và verification evidence |

## 16. Bài tập thực hành

**Bài 1 — Đọc nhánh.** Một Workflow có **Preflight — Success → Deploy**, **Preflight — Failure → Notify** và **Preflight — Always → Audit**. Nếu Preflight FAIL, node nào có thể chạy và node nào không được phép chạy? Tại sao Audit không chứng minh toàn workflow hoàn tất?

**Bài 2 — Thiết kế phát hành.** Vẽ Workflow gồm Deploy Staging, Verify Staging, Approval, Preflight Prod, Deploy Canary, Verify Canary, Deploy Remaining, Verify All và Failure Report. Gắn nhãn cụ thể **Success/Failure** cho từng cạnh.

**Bài 3 — Phê duyệt.** Approval được mở lúc 10:00 nhưng không ai phản hồi cho đến khi quá hạn. Hãy xác định các bước production được phép chạy, cách xử lý timeout và vì sao cần rà lại preflight sau một lần chờ lâu.

**Bài 4 — Preflight sai.** Một playbook preflight dùng **ignore_errors: true** cho task assert, sau đó job thành công. Phân tích vì sao nhánh Failure không chạy và sửa thiết kế để pipeline thất bại khi biến production sai.

**Bài 5 — Convergence.** Staging chạy hai phép kiểm tra song song: Verify HTTP và Verify Database. Đề xuất quy tắc hội tụ trước Approval và giải thích hậu quả nếu chọn kiểu chỉ cần một parent PASS.

**Bài 6 — RBAC.** Một operator không có quyền approve nhưng có thể launch **JT-Deploy-Remaining** trực tiếp. Hãy đề xuất các thay đổi RBAC ở cấp workflow, Job Template, inventory, credential và runner để approval không bị bỏ qua.

**Bài 7 — Artifact và version.** Một job staging dùng **set_stats** để công bố **verified_release**. Hãy thiết kế bước kiểm tra ở job production sao cho release khớp artifact đã duyệt, không lấy kỳ vọng từ chính version runtime của ứng dụng.

**Bài 8 — Nhánh lỗi.** Verify Canary FAIL vì HTTP 503, nhưng JT-Failure-Report gửi thông báo thành công. Giải thích vì sao không được chuyển sang Deploy Remaining và cần ghi những bằng chứng nào để phục vụ triage hoặc rollback.

**Bài 9 — Drift sau approval.** Từ lúc được phê duyệt đến lúc chạy production, group_vars bị thay đổi. Hãy nêu những bước phải thực thi lại và cách dùng Git commit, inventory revision, EE digest để giữ kết quả kiểm tra có ý nghĩa.

**Bài 10 — Thử đồ thị.** Dùng các playbook giả lập success/failure trong lab để kiểm tra các nhánh và approval timeout. Lập bảng PASS/FAIL của từng kịch bản và xác định điều kiện được phép công bố workflow sẵn sàng cho production.

## 17. Ghi nhớ khi thiết kế workflow AWX/Controller

- **Job Template chạy một công việc; Workflow Job Template điều phối các công việc bằng đồ thị điều kiện.**
- **On Success** dùng cho những bước tiếp theo được phép khi gate đạt; **On Failure** dùng để xử lý lỗi; **Always** không mặc nhiên là “finally” sau mọi nhánh.
- **Approval phải đứng trước công việc ghi production**, có phân quyền và timeout; deny, timeout hoặc cancel không được xem là phê duyệt.
- **Verify sau Deploy** là cổng bắt buộc. Playbook Success không chứng minh ứng dụng healthy, đúng phiên bản hay cấu hình thực tế đã phù hợp.
- **Một job báo lỗi thành công không xóa thất bại của deployment.** Theo dõi cả graph, từng child job và các tiêu chí nghiệp vụ.
- **Preflight production phải chạy sát lúc apply**, đặc biệt sau thời gian chờ phê duyệt, với inventory, host scope, commit và biến được kiểm soát.
- **Kiểm soát RBAC cả ở Job Template, workflow, credentials và runner.** Không để quyền launch trực tiếp vô hiệu hóa cổng approval.
- **Dùng Vault và credential manager**, không truyền secrets qua survey, set_stats, log hay manifest.
- **Test riêng các nhánh success/failure/approval/convergence trong lab**, sau đó mới áp dụng cho môi trường có tác động.

Khi được xây dựng đúng, workflow AWX/Controller biến một loạt thao tác Ansible rời rạc thành chuỗi có kiểm tra, phê duyệt, phạm vi rõ ràng và bằng chứng có thể truy vết. Mục tiêu không chỉ là “chạy xong playbook”, mà là **chỉ cho phép bước tiếp theo khi các điều kiện an toàn và kết quả thực tế đã được xác nhận**.
