# Thiết lập lịch chạy, thông báo và truy xuất lịch sử job

Khi Ansible chuyển từ chạy thủ công sang vận hành hạ tầng liên tục, nhóm DevOps thường cần **chạy playbook định kỳ**, **nhận cảnh báo khi job có vấn đề** và **truy vết lần chạy đã tác động tới những máy nào**. AWX và các nền tảng Automation Controller cung cấp giao diện, bộ lập lịch, tích hợp thông báo, quản lý quyền và lịch sử thực thi để thực hiện những yêu cầu đó.

Bài này thuộc chương **AWX và Controller** của lộ trình quản lý cấu hình hạ tầng bằng Ansible. Nội dung gắn với inventory, connection, playbook, modules, Jinja2, roles, collections, Ansible Vault, Execution Environments (EE) và kiểm tra thay đổi trước khi vận hành nhiều máy nhất quán. Trọng tâm là **thiết lập schedule cho job template**, **kết nối notification templates với các sự kiện**, rồi **khai thác job details, stdout và events** để xác nhận, khắc phục sự cố và kiểm toán.

> **Nguyên tắc:** Schedule trả lời **khi nào job được khởi tạo**; notification trả lời **ai cần biết kết quả**; job history trả lời **điều gì thực sự xảy ra**. Ba thành phần liên quan nhưng không thay thế nhau.

## 1. Mục tiêu học tập

Sau khi học xong, bạn có thể:

- Phân biệt **Job Template**, **Job**, **Workflow Job Template**, **Schedule** và **Notification Template**.
- Cấu hình lịch một lần, hằng ngày hoặc định kỳ bằng giao diện AWX; hiểu timezone, UTC và RRULE.
- Kiểm tra `Next Run`, bật/tắt lịch, hạn chế job trùng và chọn đúng inventory/credential/EE.
- Tạo notification Email, Slack hoặc Webhook; gắn với các sự kiện **Started**, **Success**, **Error**.
- Biết cách kiểm tra việc gửi notification thất bại mà **không nhầm với playbook thất bại**.
- Truy xuất job history qua giao diện và các endpoint REST API `/api/v2/jobs/`, `stdout`, `job_events`.
- Phân biệt log, events, activity/audit trail và chính sách lưu giữ dữ liệu.
- Thiết kế một kịch bản kiểm tra định kỳ có thể giám sát và truy vết, không lộ bí mật.

## 2. AWX/Controller đóng vai trò gì?

AWX là dự án nguồn mở cung cấp nền tảng quản lý và điều phối Ansible qua UI và API. **Red Hat Ansible Automation Controller** là sản phẩm trong hệ sinh thái Automation Platform; thuật ngữ, giao diện và tính năng cụ thể có thể thay đổi theo bản phát hành. Trong bài này, **AWX/Controller** chỉ lớp điều phối automation; hướng dẫn thao tác và endpoint minh họa dùng **AWX API v2**.

```mermaid
flowchart LR
    U["Người vận hành / CI"] --> A["AWX/Controller<br/>RBAC + Schedules"]
    G["Project từ Git"] --> A
    I["Inventory + Credentials"] --> A
    EE["Execution Environment"] --> A
    A -->|"Đến giờ chạy"| J["Job từ Job Template"]
    J -->|"Ansible/EE"| H["Managed hosts / APIs"]
    J --> EV["Stdout + Job Events + Status"]
    EV --> N["Notifications<br/>Email/Slack/Webhook"]
    EV --> Q["UI / REST API<br/>Job history"]
```

| Thành phần | Chức năng | Ví dụ |
| --- | --- | --- |
| **Project** | Trỏ tới repository chứa playbook/roles/collections | Git repository cấu hình |
| **Inventory** | Tập host/nhóm mục tiêu và biến | `staging`, `production` |
| **Credential** | Xác thực tới máy đích, SCM, API hoặc Vault | SSH key, machine credential |
| **Execution Environment** | Image chứa `ansible-core` và dependencies cho job | EE có `ansible.posix`, `community.general` |
| **Job Template** | Công thức chạy playbook với Project, inventory, credential, options | `JT-Staging-Config-Audit` |
| **Job** | **Một lần thực thi cụ thể** từ template, có ID riêng | Job ID `4821` (minh họa) |
| **Schedule** | Quy tắc tạo lần thực thi theo thời điểm/chu kỳ | Mỗi ngày, giờ định sẵn |
| **Notification Template** | Cấu hình kênh nhận thông báo dùng lại được | `Ops-Failure-Slack` |
| **Notification** | Bản ghi một lần gửi notification | Một thông báo job failed |

**Không nhầm Job Template với Job:** sửa template sẽ ảnh hưởng những lần khởi chạy sau, nhưng không biến một job đã hoàn thành thành job mới. Lịch chạy gắn vào một template/resource, còn mỗi lượt thực thi có ID, trạng thái, stdout và events riêng.

## 3. Điều kiện tối thiểu trước khi đặt lịch

Trước khi tạo schedule, cần đảm bảo:

1. **Project** truy cập được Git repository chứa playbook thực tế và đã đồng bộ nội dung phù hợp.
2. **Inventory** chọn đúng nhóm host, tránh `hosts: all` nếu không chủ đích chạy trên mọi máy.
3. **Credentials** hoạt động và chỉ có quyền cần thiết trên môi trường tương ứng; Vault password hoặc secret backend được cung cấp an toàn.
4. **Execution Environment** có `ansible-core`, collections, Python libraries và system packages tương thích với playbook.
5. **Job Template** đã được chạy thử thủ công ở staging, có kiểm tra sau chạy hoặc `--check/--diff` nếu các module hỗ trợ.
6. Người tạo lịch có **quyền** trên template/resource và các thành phần liên quan theo RBAC của AWX.
7. Hệ thống AWX có scheduler và execution capacity đang hoạt động, timezone được xác định, notification backend sẵn sàng.

Nếu template vẫn yêu cầu người dùng nhập những trường không có giá trị tại thời điểm chạy, một lịch **không có người ngồi nhập thủ công** có thể không khởi chạy được. Cần xem kỹ các tùy chọn **Prompt on Launch**, survey, credentials, inventory, limit, tags và extra variables trước khi bật lịch.

### Ví dụ playbook chỉ đọc để dùng làm bài thực hành

Giả sử inventory staging có nhóm `staging` gồm các Linux host được phép kiểm tra; playbook `playbooks/staging-connectivity.yml`:

```yaml
---
- name: Kiểm tra kết nối tới các máy staging
  hosts: staging
  gather_facts: false
  tasks:
    - name: Kiểm tra Ansible có thể thực thi module trên Linux
      ansible.builtin.ping:
      register: ping_result
      changed_when: false

    - name: Xác nhận máy đã phản hồi
      ansible.builtin.assert:
        that:
          - ping_result.ping == "pong"
        fail_msg: "Máy không trả lời Ansible ping như kỳ vọng"
```

`ansible.builtin.ping` kiểm tra đường chạy module qua kết nối Ansible, **không phải ICMP ping**. Nó cần connection và Python ở Linux managed node phù hợp. Trong môi trường Windows phải dùng module và connection thích hợp như `ansible.windows.win_ping`, không dùng ví dụ này nguyên xi.

Ví dụ chỉ kiểm tra khả năng kết nối; không tự đánh giá cấu hình ứng dụng đã đúng hoặc dịch vụ đã khỏe mạnh. Một bài kiểm tra cấu hình thực tế cần thêm assertions theo ứng dụng và mục đích vận hành.

## 4. Thiết lập Job Template trước khi tạo Schedule

Trong AWX UI, đường đi có thể khác đôi chút theo phiên bản. Một quy trình phổ biến:

1. Vào **Resources → Templates**, tạo hoặc mở **Job Template**.
2. Đặt tên có phạm vi rõ, chẳng hạn `JT-Staging-Connectivity-Check`.
3. Chọn **Job Type** thích hợp (`Run` để thực thi bình thường; `Check` nếu muốn mô phỏng và playbook hỗ trợ).
4. Chọn Project và playbook `playbooks/staging-connectivity.yml`.
5. Chọn inventory **staging**, credentials phù hợp, execution environment và các tham số giới hạn (`Limit`, `Job Tags`, `Verbosity`) nếu cần.
6. Kiểm tra các trường **Prompt on Launch**; chuẩn bị giá trị định sẵn hoặc dữ liệu survey phù hợp cho lần chạy không tương tác.
7. Lưu template rồi **Launch thủ công** trên môi trường thử nghiệm để kiểm tra kết nối, quyền và output.

Một Job Template phải được kiểm tra như một **thao tác có quyền**. Dù lịch gọi job mỗi ngày, nếu playbook chứa task thay đổi hạ tầng thì mỗi lần chạy đều có thể làm thay đổi máy đích. Vì vậy, nên phân biệt rõ template **audit/đọc trạng thái**, template **check mode** và template **apply configuration**.

## 5. Tạo lịch chạy qua giao diện AWX

Trong giao diện AWX, thông thường bạn **khởi tạo schedule từ chính resource** cần chạy: Job Template, Workflow Job Template, Project hoặc Inventory Source. Màn hình Schedules tổng hợp để xem/sửa/bật-tắt lịch; các phiên bản AWX có thể khác nhau ở cách hiển thị menu.

### Quy trình tạo schedule cho Job Template

1. Mở **Templates → JT-Staging-Connectivity-Check**.
2. Chọn tab **Schedules** → **Add**.
3. Nhập **Name**, ví dụ `Daily-Staging-Connectivity`.
4. Chọn **Start Date**, **Start Time**, **Local Time Zone** và **Repeat Frequency**.
5. Nếu UI có tùy chọn điều chỉnh launch parameters, chỉ điền những biến/credential/inventory được chính template và quyền truy cập cho phép.
6. Xem phần **Schedule Details** và các lần dự kiến chạy tiếp theo; xác nhận đúng múi giờ, đúng resource và số lần lặp.
7. Lưu; kiểm tra bản ghi có `Enabled` hay không và giá trị **Next Run**.

Ví dụ mục tiêu: kiểm tra staging **mỗi ngày lúc 09:00 theo Asia/Ho_Chi_Minh**. Để hiểu đúng lịch, phải xác minh UI đang chọn timezone nào; không coi giờ trình duyệt, giờ của controller và giờ nhập vào form luôn giống nhau. Nếu không cần giữ đúng giờ địa phương tại nơi có DST, cấu hình bằng UTC thường đơn giản hơn.

### Những loại resource có thể đặt lịch

| Resource | Lịch thực hiện gì? | Ví dụ |
| --- | --- | --- |
| Job Template | Khởi chạy một playbook qua template | Kiểm tra cấu hình staging mỗi sáng |
| Workflow Job Template | Khởi chạy toàn bộ workflow, gồm các node theo điều kiện | Kiểm tra → phê duyệt → áp dụng theo thiết kế |
| Project | Chạy cập nhật source code từ SCM | Đồng bộ Git vào AWX |
| Inventory Source | Chạy cập nhật inventory từ nguồn động | Đồng bộ máy từ cloud |
| Một số system/management job | Chạy công việc quản trị của AWX | Dọn dữ liệu cũ theo chính sách |

**Lịch Project Update khác lịch Job Template.** Một lịch cập nhật Git không tự chạy playbook, và lịch playbook không phải lúc nào cũng đồng nghĩa đã đồng bộ Git/inventory ngay trước đó. Phải kiểm tra các tùy chọn cập nhật project/inventory trên launch hoặc thiết kế workflow với thứ tự rõ ràng nếu cần dùng dữ liệu mới nhất.

## 6. RRULE, UTC và thời điểm thực tế

AWX sử dụng biểu diễn lịch kiểu **RRULE** theo RFC 5545 với các quy tắc bổ sung. Khi thao tác qua UI, bạn không nhất thiết phải viết RRULE; khi dùng REST API hoặc khai báo bằng automation, hiểu cú pháp giúp tránh sai lịch.

### RRULE đơn giản

```text
DTSTART:20300115T020000Z RRULE:FREQ=DAILY;INTERVAL=1;COUNT=7
```

Ý nghĩa:

- `DTSTART:20300115T020000Z`: thời điểm bắt đầu **ngày 15/01/2030 lúc 02:00 UTC** (ngày tương lai dùng làm ví dụ).
- `FREQ=DAILY`: chu kỳ theo ngày.
- `INTERVAL=1`: mỗi ngày một lần.
- `COUNT=7`: tổng cộng tối đa bảy thời điểm theo quy tắc.

Nếu múi giờ Việt Nam (UTC+07:00) không thay đổi, `02:00 UTC` tương ứng **09:00 tại Việt Nam**. Ví dụ này chỉ minh họa; trước khi tạo lịch thật, phải tính theo timezone thực tế và xem **Next Run** sau khi lưu.

Ví dụ một lịch thứ Hai đến thứ Sáu:

```text
DTSTART:20300114T020000Z RRULE:FREQ=WEEKLY;INTERVAL=1;BYDAY=MO,TU,WE,TH,FR
```

Ngày bắt đầu và danh sách ngày trong tuần phải nhất quán với mục tiêu. Lịch không có `COUNT` hoặc `UNTIL` có thể tiếp tục chạy không giới hạn cho đến khi bị tắt/xóa.

### Khai báo timezone trong DTSTART

AWX hỗ trợ dạng có timezone:

```text
DTSTART;TZID=Asia/Ho_Chi_Minh:20300115T090000 RRULE:FREQ=DAILY;INTERVAL=1;COUNT=7
```

Khi dùng một timezone có Daylight Saving Time, cách quy đổi giờ có thể phức tạp. Tài liệu AWX cảnh báo lịch được xử lý theo UTC và các lịch lặp đặt một giờ địa phương có thể dịch chuyển tương đối khi DST đổi. Với giờ vận hành quan trọng, hãy dùng **schedule preview** hoặc xem danh sách occurrence theo cả local time/UTC để xác nhận vào những thời điểm chuyển DST.

### Những giới hạn RRULE cần biết

- Có `DTSTART` với timezone xác định: hậu tố `Z` cho UTC hoặc `TZID` hợp lệ.
- Có ít nhất một `RRULE` và `INTERVAL`.
- Không dùng `FREQ=SECONDLY`; các tổ hợp lặp phức tạp có giới hạn.
- Không tự kết hợp `COUNT` và `UNTIL` trong cùng rule.
- Khi sửa lịch đang chạy, phải kiểm tra lại **Next Run** và số lần dự kiến.

Đừng dùng ví dụ RRULE ở đây để lập lịch production khi chưa đối chiếu giới hạn phiên bản AWX thực tế.

## 7. Bật, tắt, sửa lịch và kiểm soát job trùng

Sau khi tạo lịch, trong màn hình **Schedules** hoặc tab Schedules của resource, bạn có thể xem tên, đối tượng gắn lịch, trạng thái bật/tắt và **Next Run**. Một số điểm vận hành:

- **Disable** ngăn những lần chạy mới từ schedule đó; nó **không mặc nhiên hủy job đang chạy**.
- **Enable** lại cho phép các lần dự kiến trong tương lai; không giả định AWX sẽ chạy bù toàn bộ các lần đã bỏ lỡ khi lịch tắt.
- Nếu cần đổi giờ chạy, sửa schedule có kiểm soát và đối chiếu giờ local/UTC sau khi lưu.
- Nếu job chạy lâu hơn chu kỳ, có nguy cơ **xếp hàng hoặc chồng lấn**, tùy tính năng và cấu hình **Allow Simultaneous Jobs**, capacity và loại template.
- Nên tránh có hai lịch trùng logic trên cùng template nếu không cố ý; kiểm tra thêm những nguồn launch khác như API, người dùng và workflows.

Ví dụ: một job sửa cấu hình chạy 45 phút nhưng schedule lặp mỗi 30 phút. Việc để hai lượt chạy tác động lên cùng host có thể tạo xung đột, restart lặp hoặc trạng thái không xác định. Biện pháp là giảm tần suất, dùng thiết kế idempotent, giới hạn đồng thời, hoặc chuyển sang workflow với các bước phụ thuộc rõ ràng.

**Không dùng lịch để thay cơ chế phê duyệt thay đổi production.** Nếu cần approval, hãy thiết kế workflow/roles/permissions và chính sách thay đổi độc lập; lịch chỉ là tín hiệu khởi chạy đúng thời điểm.

## 8. Đọc lịch qua REST API

AWX cung cấp REST API v2. Các endpoint thường dùng:

| Thao tác | Endpoint | Ý nghĩa |
| --- | --- | --- |
| Liệt kê lịch | `GET /api/v2/schedules/` | Xem schedule, enabled, next run và metadata |
| Đọc một lịch | `GET /api/v2/schedules/{id}/` | Xem rule và resource của lịch |
| Liệt kê lịch của Job Template | `GET /api/v2/job_templates/{id}/schedules/` | Xác định các lịch thuộc template |
| Tạo lịch cho Job Template | `POST /api/v2/job_templates/{id}/schedules/` | Tạo một schedule, yêu cầu quyền phù hợp |
| Sửa/tắt lịch | `PATCH /api/v2/schedules/{id}/` | Thay một số thuộc tính, ví dụ enabled |
| Xem occurrence thử | `POST /api/v2/schedules/preview/` | Kiểm tra các thời điểm tính từ RRULE |

Các URL trên là đường dẫn API của AWX được tài liệu hóa; người dùng phải thay `{id}` bằng ID thật **trên hệ thống họ có quyền**. Không xem URL mẫu là một AWX server đang hoạt động.

### Chuẩn bị biến kết nối an toàn

Ví dụ Bash dành cho môi trường đã có quyền truy cập AWX:

```bash
# URL giả định: thay bằng HTTPS endpoint của AWX riêng.
AWX_URL="https://awx.example.test"

# AWX_TOKEN phải được CI/secret manager hoặc phiên đăng nhập an toàn
# cấp sẵn. Không ghi literal token trong tài liệu, Git hay shell history.
test -n "$AWX_TOKEN" || { echo "Chưa có AWX_TOKEN"; exit 1; }
```

Sử dụng token có phạm vi quyền tối thiểu và TLS hợp lệ. Trong ví dụ `curl`, biến token được mở rộng thành giá trị header khi chạy; **trên máy dùng chung, đối số tiến trình có thể bị quan sát**. Khi triển khai quy trình nhạy cảm, ưu tiên cơ chế CLI/SDK hoặc secret handling được phê duyệt, tránh đưa token vào command history, tracing và log.

### Liệt kê lịch hiện hữu (chỉ đọc)

```bash
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/schedules/?page_size=20&order_by=-id"
```

Đọc lịch gắn với Job Template ID `42` (**ID minh họa**):

```bash
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/job_templates/42/schedules/"
```

Kết quả thường là JSON phân trang với `count`, `next`, `previous` và `results`. Không kết luận “chỉ có 20 lịch” nếu response còn `next`. Muốn tự động hóa audit cần đi theo pagination và lọc dựa trên field chính thức của API phiên bản đang dùng.

### Xem trước thời điểm chạy bằng RRULE

Ví dụ body gửi tới endpoint preview (mẫu để thực hành trong lab có quyền):

```json
{
  "rrule": "DTSTART:20300115T020000Z RRULE:FREQ=DAILY;INTERVAL=1;COUNT=7"
}
```

AWX có thể trả danh sách ngày giờ tương lai theo local và UTC để người vận hành kiểm tra trước khi tạo schedule. Nếu môi trường không hỗ trợ endpoint theo mẫu, xem tài liệu API ngay tại `/api/` của phiên bản AWX triển khai.

### Ví dụ API tạo lịch (thao tác ghi — chỉ dùng trong lab được phép)

Payload minh họa:

```json
{
  "name": "Lab-Daily-Staging-Check",
  "enabled": false,
  "rrule": "DTSTART:20300115T020000Z RRULE:FREQ=DAILY;INTERVAL=1;COUNT=7",
  "extra_data": {}
}
```

Có thể gửi JSON đó bằng `POST /api/v2/job_templates/42/schedules/` nếu có quyền thích hợp. Giá trị `enabled: false` giúp bản nháp **chưa tự chạy**; sau khi người vận hành xác minh đúng resource, các occurrence và thông số launch thì mới bật schedule theo quy trình.

Lưu ý: tạo lịch có thể bị từ chối nếu thiếu quyền hoặc các trường launch cần thiết của template. **Không tự động thử POST lên AWX thật từ bài học này**; đây là ví dụ request để hiểu API.

## 9. Notification Template và Notification khác nhau thế nào?

**Notification Template** định nghĩa cách gửi thông tin: email server, người nhận, Slack channel, Webhook URL và tùy chọn bảo mật. **Notification** là kết quả của một lần AWX thử gửi theo template đó khi sự kiện xảy ra.

```mermaid
flowchart LR
    J["Job / Workflow / Project Update"] --> E{"Sự kiện"}
    E -->|"Started"| S["Notification templates cho Started"]
    E -->|"Success"| U["Notification templates cho Success"]
    E -->|"Error / Failed"| F["Notification templates cho Error"]
    S --> N["Notification records"]
    U --> N
    F --> N
    N --> O["Email / Slack / Webhook"]
    N --> A["Trạng thái gửi<br/>thành công hoặc lỗi"]
```

Các loại thường gặp:

| Kênh | Trường cấu hình tiêu biểu | Điểm cần kiểm tra |
| --- | --- | --- |
| Email | SMTP server, cổng, TLS, credential, địa chỉ người nhận | Gửi thử, spam filter, SMTP authentication |
| Slack | Token/endpoint và channel | Quyền channel, token, tích hợp bot/webhook |
| Webhook | HTTPS URL, headers, nội dung payload | Phía nhận trả HTTP đúng, kiểm tra xác thực, không lộ thông tin |
| PagerDuty/Mattermost và hệ khác | Thông số tích hợp theo loại được AWX hỗ trợ | Chính sách gửi cảnh báo và quyền nhận |

**Thông báo gửi lỗi không tự làm Job Template chuyển từ successful sang failed.** AWX ghi trạng thái gửi notification thành một đối tượng riêng. Vì vậy, luôn kiểm tra **cả job status lẫn notification status** khi xác minh luồng giám sát.

## 10. Tạo và gắn notification trong AWX UI

### Tạo một Notification Template

1. Mở mục **Notifications** trong phần quản trị/tài nguyên của AWX.
2. Chọn **Add** và nhập tên mô tả mục đích, ví dụ `Ops-Staging-Job-Error`.
3. Chọn Organization và Type, ví dụ **Email** hoặc **Webhook**.
4. Điền các trường của loại đó, sử dụng credential/token quản lý an toàn; không nhập dữ liệu bí mật vào phần description.
5. Lưu template. Dùng chức năng **Test** để xác minh kênh gửi nếu phiên bản/UI hỗ trợ.

### Gắn template vào sự kiện của Job Template

1. Mở **Templates → JT-Staging-Connectivity-Check**.
2. Chọn tab **Notifications**.
3. Bật hoặc gắn notification template cho sự kiện mong muốn:
   - **Started:** thông báo khi job bắt đầu.
   - **Success:** thông báo khi job hoàn tất thành công.
   - **Error:** thông báo khi job thất bại hoặc có lỗi được AWX coi là trigger lỗi.
4. Lưu thay đổi; chạy một job thử nghiệm và đối chiếu **job → notifications** trong AWX.

Ví dụ lựa chọn vận hành: môi trường staging chỉ gửi **Error** tới channel nhóm; production gửi **Started** và **Error** tới nhóm trực, còn **Success** có thể chỉ dùng trong báo cáo tổng hợp. Điều này giảm việc lặp cảnh báo quá nhiều khiến người nhận bỏ qua sự cố thật.

**Giao diện có thể hiển thị “Failure” thay cho “Error” tùy phiên bản hoặc bản phân phối**, nhưng trong AWX API, quan hệ thường đặt tên `notification_templates_error`. Khi tự động hóa bằng API, luôn dùng tên endpoint chính thức.

## 11. Kế thừa notification và tránh gửi trùng

AWX có cơ chế **kế thừa notification** theo các resource:

- Job Template có thể nhận notifications gắn trực tiếp **và** kế thừa từ Project/Organization liên quan.
- Project Update có thể dùng notifications gắn với Project và Organization.
- Inventory Update thường có quan hệ với Organization và có thể nhận notification ở cấp phù hợp.
- Workflow và các job templates con có thể cùng phát notification khi chạy.

Do đó, nếu vừa bật notification `Started` ở Workflow Job Template vừa bật `Started` ở từng Job Template con, người nhận có thể nhận **nhiều thông báo** từ một lần chạy workflow. Đây không nhất thiết là lỗi gửi trùng của backend; các notifications có thể đại diện cho **nhiều đối tượng/sự kiện khác nhau**.

Checklist khi thấy quá nhiều thông báo:

1. Xác định Notification Template được gắn ở **Organization, Project, Job Template, Workflow** hay nhiều cấp.
2. Kiểm tra trigger `Started`, `Success` và `Error` nào đang được bật ở từng cấp.
3. Đối chiếu ID job cha/con và loại job trong payload.
4. Cân nhắc giữ một nguồn cảnh báo sự cố tổng hợp ở workflow hoặc ở từng bước quan trọng tùy nhu cầu điều tra.
5. Nếu gửi qua webhook, hệ thống nhận nên hỗ trợ xử lý lặp có kiểm soát dựa vào ID/sự kiện thay vì giả định chỉ đến một lần.

## 12. Tùy chỉnh nội dung thông báo một cách an toàn

AWX hỗ trợ **custom notification messages** bằng Jinja2 cho các trường được công bố, ví dụ `job.id`, `job.name`, `job.status` và metadata liên quan. Một mẫu thông điệp ngắn có thể là:

```jinja2
AWX job {{ job.id }} ({{ job.name }}) đã hoàn tất: {{ job.status }}
```

Nội dung được render theo **ngữ cảnh notification của AWX**, không hoàn toàn giống tập biến trong playbook. Không tự giả định mọi biến từ `group_vars` hay `hostvars` đều có thể truy cập trong notification Jinja2; sử dụng danh sách **Supported Attributes** của AWX.

Nên đưa vào thông báo:

- Tên và ID job, loại resource/job template.
- Trạng thái và mốc thời gian.
- Môi trường/inventory khi trường đó được cung cấp và chính sách cho phép.
- Link dẫn người có quyền tới trang Job Details để tra cứu thêm.

Không nên đưa:

- Giá trị Vault đã giải mã, passwords, tokens hoặc private keys.
- Toàn bộ `extra_vars`, inventory, stdout dài hoặc log chứa dữ liệu nội bộ.
- Webhook URL có token được nhúng trong query string.

Các loại notification có cách biểu diễn message/body khác nhau: email có thể dùng body nhiều dòng, webhook thường cần payload có cấu trúc. Phải thử trên endpoint **sandbox** trước khi đưa thay đổi vào production.

## 13. Kiểm tra trạng thái notification bằng API

Các endpoint hữu ích:

| Thao tác | Endpoint |
| --- | --- |
| Danh sách Notification Templates | `GET /api/v2/notification_templates/` |
| Thông tin một Notification Template | `GET /api/v2/notification_templates/{id}/` |
| Danh sách notifications thực tế | `GET /api/v2/notifications/` |
| Xem một notification | `GET /api/v2/notifications/{id}/` |
| Notifications của một job | `GET /api/v2/jobs/{id}/notifications/` |
| Notifications Error của Job Template | `GET /api/v2/job_templates/{id}/notification_templates_error/` |
| Notifications Success của Job Template | `GET /api/v2/job_templates/{id}/notification_templates_success/` |
| Notifications Started của Job Template | `GET /api/v2/job_templates/{id}/notification_templates_started/` |

Ví dụ **chỉ đọc**:

```bash
# Dùng AWX_URL và AWX_TOKEN đã cấp an toàn.
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/jobs/4821/notifications/"

curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/notifications/?page_size=20&order_by=-id"
```

Job ID `4821` là giá trị ví dụ. Nếu danh sách rỗng, kiểm tra template có gắn notification ở đúng event/cấp hay không, sự kiện có thực sự xảy ra không và người gọi API có quyền xem object không. Nếu có notification nhưng báo lỗi, xem **delivery status/diagnostic** riêng của notification, không chỉ job status.

### Test notification không đồng nghĩa test toàn bộ luồng job

Nút **Test** của Notification Template chỉ kiểm tra khả năng gửi thông điệp thử tới backend trong ngữ cảnh nhất định. Nó không chứng minh trigger của Job Template đã được bật, cũng không chứng minh tất cả các trường custom Jinja2 sẽ có giá trị đúng khi job thật chạy. Cần chạy thử một job trong môi trường kiểm soát và quan sát bản ghi Notification để kiểm tra từ đầu tới cuối.

## 14. Job history lưu những thông tin nào?

Khi một Job Template được launch thủ công, theo lịch, workflow hoặc API, AWX tạo một **job instance có ID riêng**. Tại **Jobs** trong UI hoặc tab **Completed Jobs** của template, người vận hành có thể thấy trạng thái và mở trang chi tiết.

| Nhóm dữ liệu | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Định danh | Job ID, name, job type | Phân biệt các lần chạy |
| Nguồn launch | Scheduled, manual, workflow, API | Trả lời ai/cái gì kích hoạt job |
| Thời gian | Created, started, finished, elapsed | Xác định thời điểm, độ trễ và thời lượng |
| Đối tượng | Job Template, Project, Inventory | Xác định playbook chạy ở đâu |
| Mã nguồn/runtime | SCM revision, Execution Environment | Phục vụ tái hiện kết quả và truy vết |
| Phân quyền | Credentials, người khởi chạy, organization | Kiểm tra phạm vi quyền và trách nhiệm |
| Kết quả tổng thể | Successful, Failed, Running, Canceled,... | Tình trạng của lần chạy |
| Kết quả chi tiết | Stdout, task events, host summaries | Tìm task/host bị lỗi hoặc thay đổi |
| Thông báo | Notification records và delivery status | Xác định cảnh báo có được gửi hay không |

Một job `successful` nghĩa là Ansible/AWX báo chạy xong theo điều kiện của job; **không chứng minh mọi yêu cầu nghiệp vụ đã đạt** nếu playbook không có health checks và assertions cần thiết.

## 15. Phân biệt các trạng thái job khi xem lịch sử

Các trạng thái thường gặp:

| Trạng thái | Ý nghĩa vận hành |
| --- | --- |
| `new` / `pending` | Job được tạo, đang chờ các điều kiện cần thiết |
| `waiting` | Job đang đợi trong hàng đợi trước khi thực thi |
| `running` | Playbook đang thực thi |
| `successful` | Hoàn thành thành công theo Ansible/AWX |
| `failed` | Thực thi không thành công |
| `error` | Có lỗi ở tầng điều phối/thực thi; xem chi tiết tùy trường hợp |
| `canceled` | Job bị hủy |

**Job chạy trễ không đồng nghĩa schedule sai.** Nếu `Next Run` đã đến nhưng job còn `pending`/`waiting`, cần kiểm tra scheduler, capacity, instance group, dependency job, số lượt chạy đồng thời và các job đang chiếm tài nguyên. Lịch chỉ đặt yêu cầu thực thi; **không bảo đảm job được bắt đầu đúng tới từng giây**.

Không suy diễn mọi `failed` là lỗi kết nối SSH: lỗi có thể đến từ syntax/runtime, credential, inventory, task assertion, module, project sync hoặc capacity. Dựa vào stdout và events để định vị.

## 16. Truy xuất job history qua AWX UI

Quy trình điều tra một lịch kiểm tra staging:

1. Vào **Jobs**, tìm job theo tên template, trạng thái, mốc thời gian hoặc ID nếu UI phiên bản đó hỗ trợ các bộ lọc tương ứng.
2. Mở job cụ thể, xem **Details**: status, inventory, project, playbook, credential, execution environment và thời gian.
3. Chọn **Output/Stdout** để xem thứ tự plays và tasks; tìm dòng `FAILED`, `UNREACHABLE` hoặc thông báo lỗi.
4. Dùng bộ lọc **Events** để thu hẹp host và loại sự kiện như failed, unreachable, skipped hoặc changed.
5. Mở từng dòng event để xem host, task, module và dữ liệu chi tiết được AWX cung cấp.
6. Nếu cần đánh giá toàn bộ môi trường, xem **host summaries** và số máy `ok/changed/failed/unreachable`.
7. Kiểm tra **Notifications** liên quan để biết cảnh báo đã được gửi hay thất bại.
8. So sánh lần chạy gần nhất với lần thành công trước đó: khác **SCM revision, EE image, inventory, variables, credentials hoặc thời điểm** nào?

Không chỉ tải một log lớn về rồi tìm bằng mắt: output có thể chứa hàng nghìn events, có giới hạn hiển thị và có dữ liệu nhạy cảm. AWX hỗ trợ lọc event theo tiêu chí để giảm khối lượng và tránh chia sẻ thừa.

## 17. REST API để liệt kê và đọc job cụ thể

Các endpoint API v2 thường dùng:

| Nhu cầu | Endpoint |
| --- | --- |
| Danh sách tất cả playbook jobs | `GET /api/v2/jobs/` |
| Một job theo ID | `GET /api/v2/jobs/{id}/` |
| Jobs tạo từ Job Template | `GET /api/v2/job_templates/{id}/jobs/` |
| Stdout của job | `GET /api/v2/jobs/{id}/stdout/` |
| Task/host events của job | `GET /api/v2/jobs/{id}/job_events/` |
| Tóm tắt các host | `GET /api/v2/jobs/{id}/job_host_summaries/` |
| Notifications của job | `GET /api/v2/jobs/{id}/notifications/` |
| Activity stream liên quan | `GET /api/v2/jobs/{id}/activity_stream/` |
| Workflow jobs | `GET /api/v2/workflow_jobs/` |

### Liệt kê jobs gần nhất

```bash
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/jobs/?page_size=20&order_by=-id"
```

Nếu máy chạy lệnh có `jq`:

```bash
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/jobs/?page_size=20&order_by=-id" \
  | jq '.results[] | {id, name, status, launch_type, started, finished, elapsed}'
```

`jq` là công cụ xử lý JSON cài **trên máy gọi API**, không phải thành phần bắt buộc của AWX. Dữ liệu trong `results` phụ thuộc quyền RBAC của token; tiếp tục theo trường `next` nếu có nhiều trang.

### Đọc một job và các sự kiện

```bash
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/jobs/4821/"

curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/jobs/4821/job_events/?page_size=50&order_by=counter"

curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/jobs/4821/job_host_summaries/"
```

`counter` giúp sắp xếp theo thứ tự event nếu API phiên bản triển khai hỗ trợ. Khi điều tra job có lượng events lớn, dùng pagination và lọc phía API thay vì tải mọi event rồi in vào CI log.

### Đọc stdout dạng văn bản

```bash
curl -fsS \
  -H "Authorization: Bearer $AWX_TOKEN" \
  "$AWX_URL/api/v2/jobs/4821/stdout/?format=txt"
```

Đầu ra `stdout` hỗ trợ xem diễn biến Ansible, nhưng **không phải nguồn duy nhất** cho trạng thái gửi thông báo, metadata của template hay activity stream. Nếu muốn phân tích host/task có cấu trúc, dùng `job_events` và `job_host_summaries`.

**Chú ý bảo mật:** tránh redirect stdout thật ra file chia sẻ, artifact CI hoặc ticket công khai. Dù AWX hỗ trợ che một số dữ liệu, playbook có task debug/template không được bảo vệ vẫn có thể in secrets. Sử dụng `no_log: true` cho task nhạy cảm và kiểm tra cơ chế log của các plugins liên quan.

## 18. Job history, events và activity stream khác nhau

Ba nguồn dữ liệu phục vụ các câu hỏi khác nhau:

| Nguồn | Trả lời | Ví dụ |
| --- | --- | --- |
| **Job record** | Lần chạy nào, trạng thái gì, chạy lúc nào, dùng template nào? | Job ID 4821 failed |
| **Job stdout/events** | Task/host nào thành công, thay đổi hoặc thất bại? | Task `Copy config` failed trên host staging-02 |
| **Activity stream/audit trail** | Ai tạo/sửa/xóa đối tượng cấu hình trong AWX? | Người dùng thay schedule, credential liên kết hoặc template |

Ví dụ một lịch đang chạy tốt bỗng gây lỗi từ sáng thứ Hai. Job history cho thấy failed từ job ID mới, events chỉ ra task kết nối host thất bại, còn activity stream và thông tin project revision giúp điều tra có ai sửa inventory/template hoặc bản Git trước đó không.

**Không kết luận chỉ từ activity stream** rằng một thay đổi Git đã được deploy. Git commit, Project Sync, Job launch và task execution là những sự kiện khác nhau; phải nối lại bằng thời gian, ID, revision và bằng chứng thực thi.

## 19. Giữ lịch sử job và bảo vệ dữ liệu

AWX có những cơ chế cleanup/management job và chính sách quản trị dữ liệu cần được cấu hình theo phiên bản và yêu cầu tổ chức. Khi xóa job/history, stdout và events tương ứng có thể không còn để điều tra về sau.

Những câu hỏi cần giải quyết trước khi đặt retention:

- Cần giữ bao lâu theo yêu cầu audit, bảo mật và pháp lý?
- Những job nào cần lưu stdout/events ngoài AWX vào hệ thống log tập trung có phân quyền?
- Có nguy cơ logs chứa địa chỉ nội bộ, secrets, command output hoặc dữ liệu cá nhân không?
- Cần backup/restore dữ liệu AWX theo chính sách nào?
- Dung lượng database tăng theo số job và task events nhanh đến mức nào?
- Người xem lịch sử có quyền đúng phạm vi Organization/Inventory hay không?

**Không nên xóa lịch sử chỉ để giảm dung lượng mà không đánh giá tác động kiểm toán.** Đồng thời, không nên giữ logs chứa secret vô thời hạn. Cần cân bằng dữ liệu phải lưu, quyền truy cập, thời hạn giữ và cơ chế redaction.

Trong playbook vận hành, tránh in secret bằng `debug`; với tác vụ có mật khẩu/token:

```yaml
- name: Cấu hình thông tin xác thực ứng dụng
  ansible.builtin.template:
    src: app-secret.conf.j2
    dest: /etc/example-app/secret.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
```

`no_log: true` giúp hạn chế thông tin trong Ansible output; `diff: false` tránh yêu cầu hiển thị nội dung nhạy cảm qua diff mode. Hai tùy chọn này **không thay thế** quyền filesystem, bảo mật Vault, secret manager và quản lý log/plugin bên ngoài.

## 20. Tình huống vận hành: kiểm tra staging mỗi sáng

Giả sử một nhóm có 30 Linux host staging, cần kiểm tra kết nối mỗi ngày trước giờ làm việc. Mong muốn: nếu có host không kết nối được, người trực nhận cảnh báo và truy xuất được job ID, host lỗi và commit đã chạy.

### Thiết kế

| Thành phần | Cấu hình minh họa |
| --- | --- |
| Project | Git repository chứa `playbooks/staging-connectivity.yml` |
| Inventory | `inventory-staging`, nhóm `staging` |
| Credential | Machine credential chỉ có quyền cần thiết trên staging |
| EE | Image có Python, `ansible-core` và collection cần thiết |
| Job Template | `JT-Staging-Connectivity-Check` |
| Schedule | `Daily-Staging-Connectivity`; chạy mỗi ngày tại thời điểm thống nhất |
| Notification | `Ops-Staging-Job-Error` bật **Error** |
| Job history | Ghi ID, launch_type, revision, status, started/finished, failed/unreachable hosts |

### Các bước kiểm tra theo thứ tự

1. Test Job Template thủ công với một vài host staging; xác nhận `--list-hosts`/phạm vi inventory phù hợp và playbook không tạo thay đổi không cần thiết.
2. Tạo Notification Template với kênh test; thử gửi notification trước khi gắn vào job.
3. Gắn notification ở event **Error** của Job Template.
4. Tạo Schedule **disabled** trước; xem `Next Run` và xác nhận giờ local/UTC.
5. Bật Schedule theo phê duyệt và chờ một lượt chạy trong lab/staging; không cần cố ý làm host production lỗi để kiểm tra notification.
6. Tìm **job ID mới** từ Job Template, đọc status và `launch_type`; đối chiếu started/finished, revision, inventory.
7. Nếu job lỗi, xem job events/host summary để xác định host bị lỗi; xem notifications để biết cảnh báo đã gửi thành công không.
8. Khi đã xác minh, viết ngắn một bản ghi vận hành: job ID, run time, status, lý do lỗi, người xử lý và đường link nội bộ tới job.

Đặc biệt, job có thể **successful nhưng không có thông báo** vì ta chỉ bật notification khi Error — đó là hành vi đúng thiết kế. Ngược lại, job **failed nhưng notification cũng failed** là hai sự cố cần xử lý riêng.

## 21. Lỗi thường gặp và hướng chẩn đoán

| Triệu chứng | Cần kiểm tra trước |
| --- | --- |
| Không tạo được schedule | Quyền RBAC, loại resource, trường bắt buộc, prompt/survey và API validation |
| Schedule có nhưng không chạy | `enabled`, `Next Run`, scheduler health, giờ UTC, resource còn tồn tại |
| Job được tạo nhưng luôn `pending`/`waiting` | Capacity, instance group, execution nodes, dependencies, giới hạn đồng thời |
| Lịch chạy sai giờ | Timezone khi tạo, UTC conversion, DST, recurrence và giờ hệ thống |
| Job chạy nhưng dùng Git revision cũ | Project sync settings, SCM update history, revision được job sử dụng |
| Job chạy lên host ngoài ý muốn | Inventory, `hosts:`, limit, variables, template prompt/survey |
| Job thành công nhưng không có email/Slack | Trigger Success chưa được gắn, backend chưa test, notification bị lỗi |
| Gửi trùng notifications | Inheritance từ Project/Organization hoặc workflow và job templates đều bật |
| Template gửi notification test thành công, job thật không gửi | Liên kết/trigger chưa đúng hoặc job chưa gặp event tương ứng |
| Notification báo failed nhưng job successful | Lỗi delivery độc lập với job; xem đối tượng Notification |
| API trả 401 hoặc 403 | Token thiếu/hết hiệu lực, quyền RBAC không phù hợp |
| API trả 404 | Sai ID/endpoint, object đã bị xóa hoặc token không được phép thấy resource |
| Job events không đủ sau lâu ngày | Chính sách retention/cleanup, quyền hoặc quá trình migration/cập nhật |
| Stdout có secrets | Playbook/plugin log thiếu che giấu; rà soát `no_log`, diff, artifact và xử lý secret bị lộ |

### Chẩn đoán từ schedule tới host

```text
Không có job mới?
    → Kiểm tra Schedule (enabled, next_run, timezone)
    → Kiểm tra scheduler, quyền và resource

Có job nhưng chưa chạy?
    → Kiểm tra pending/waiting, capacity, dependencies

Job running/failed?
    → Mở Job Details
    → Kiểm tra inventory, SCM revision, credential, EE
    → Xem stdout, job_events, host summaries

Job đã tạo notification?
    → Xem notification record và delivery status
    → Nếu lỗi: kiểm tra Email/Slack/Webhook backend
```

## 22. Bài tập tự kiểm tra

**Câu 1.** AWX tạo lịch cho Job Template lúc 09:00 mỗi ngày. Tới 09:05 chưa có máy nào được kiểm tra, nhưng có một job ở trạng thái `waiting`. Có thể kết luận schedule sai không?

**Đáp án:** Chưa. Job đã được tạo, nhưng đang chờ năng lực thực thi hoặc phụ thuộc. Cần kiểm tra queue, instance group/capacity và các job khác; lịch không đảm bảo thực thi đúng tới từng giây.

**Câu 2.** Job `successful` nhưng Webhook Notification báo `failed`. Playbook có phải chạy lại không?

**Đáp án:** Không chỉ vì lỗi notification. Đây là hai kết quả riêng: playbook có thể đã thành công, còn Webhook gửi lỗi. Điều tra endpoint, auth và retry delivery theo quy trình, không relaunch job có tác động lên hạ tầng một cách tùy tiện.

**Câu 3.** Vì sao cùng một workflow có thể gửi ba thông báo `Started`?

**Đáp án:** Có thể workflow và các job templates con cùng cấu hình Started notification hoặc có kế thừa từ cấp Project/Organization. Phải xem các cấp và ID job thực tế trước khi cho rằng AWX gửi trùng.

**Câu 4.** API nào xem kết quả lệnh Ansible của job `4821`, và API nào xem các sự kiện theo task/host?

**Đáp án:** `GET /api/v2/jobs/4821/stdout/?format=txt` để xem stdout, và `GET /api/v2/jobs/4821/job_events/` để xem job events. Đây là ID giả lập, cần thay bằng ID thật.

**Câu 5.** Tạo schedule cho job có field “Prompt on Launch” yêu cầu người dùng nhập một biến. Lịch có chắc chạy được như khi nhấn Launch trong UI không?

**Đáp án:** Không chắc. Schedule không có người nhập khi tới giờ. Cần cung cấp giá trị được phép trong schedule/survey hoặc điều chỉnh template để tất cả tham số bắt buộc có giá trị hợp lệ.

**Câu 6.** Job history hiển thị `successful` nhưng ứng dụng trả HTTP 500. Cần cải thiện điều gì?

**Đáp án:** Playbook cần xác minh hậu điều kiện/health check thực tế, dùng assertions hoặc module kiểm tra HTTP phù hợp. AWX chỉ báo kết quả theo những việc playbook yêu cầu.

## 23. Checklist vận hành định kỳ bằng AWX

- [ ] Job Template đã được kiểm tra ở staging, có inventory, credentials và EE phù hợp.
- [ ] Schedule gắn đúng resource, timezone, recurrence và `Next Run`.
- [ ] Mỗi lịch có tên, chủ sở hữu, mục đích và phạm vi môi trường rõ ràng.
- [ ] Các trường Prompt on Launch/survey có giá trị không tương tác hợp lệ.
- [ ] Đã cân nhắc thời lượng job, giới hạn đồng thời, capacity và khả năng chạy trùng.
- [ ] Notification Template đã được thử gửi qua kênh được phê duyệt.
- [ ] Notification được gắn đúng Started/Success/Error, không bị kế thừa gây cảnh báo thừa.
- [ ] Không gửi secret, inventory nội bộ hoặc toàn bộ stdout vào notification công khai.
- [ ] Có cách tra cứu job ID, template, SCM revision, thời gian, status và launch type.
- [ ] Biết dùng job events, host summary và stdout để chẩn đoán.
- [ ] Có chính sách RBAC và retention cho job history, events và audit trail.
- [ ] API token có quyền tối thiểu; các lệnh/tệp log không làm lộ credential.
- [ ] Có quy trình tắt schedule, ngừng rollout và xử lý sự cố khi thay đổi production.
- [ ] Có kiểm chứng sau mỗi thay đổi schedule/notification hoặc nâng cấp AWX.

## Ghi nhớ

- **Schedule** tạo các lần thực thi theo thời điểm; **Job Template** mô tả cách chạy; mỗi **Job** có ID và trạng thái riêng.
- **Notification Template** định nghĩa cách gửi; **Notification** lưu trạng thái một lần gửi. Lỗi gửi cảnh báo không đồng nghĩa playbook thất bại.
- **Timezone/RRULE/UTC** quyết định thời điểm thực tế; luôn xác nhận `Next Run` và các occurrence dự kiến.
- **Job history** cần được đọc cùng `stdout`, `job_events`, `job_host_summaries`, Git revision và activity stream để điều tra đầy đủ.
- **Lịch chạy tự động không thay RBAC, kiểm tra an toàn hay quy trình phê duyệt production**. Phải kiểm soát secrets, capacity, idempotence và retention.

### Tài liệu tham khảo

- [AWX User Guide — Schedules](https://docs.ansible.com/projects/awx/en/latest/userguide/scheduling.html): tạo lịch qua UI, timezone, UTC, bật/tắt lịch và Next Run.
- [AWX User Guide — Notifications](https://docs.ansible.com/projects/awx/en/latest/userguide/notifications.html): Notification Templates, inheritance, Started/Success/Error và trạng thái gửi.
- [AWX User Guide — Job Templates](https://docs.ansible.com/projects/awx/en/latest/userguide/job_templates.html): Notifications, Completed Jobs và cấu hình template.
- [AWX User Guide — Jobs](https://docs.ansible.com/projects/awx/en/latest/userguide/jobs.html): job status, stdout, host events, filters và job details.
- [AWX REST API Reference](https://docs.ansible.com/projects/awx/en/latest/rest_api/api_ref.html): các endpoint Job Templates, Schedules, Jobs và Notifications.
- [AWX OpenAPI Explorer](https://docs.ansible.com/projects/awx/en/latest/open_api/explorer.html): tra cứu endpoint, fields, quyền và ví dụ REST theo phiên bản.
- [AWX — Scheduled Jobs / RRULE](https://github.com/ansible/awx/blob/devel/docs/schedules.md): RRULE, timezone và schedule preview cho API.
- [Ansible — Validating tasks with check/diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): giới hạn của mô phỏng thay đổi trước khi chạy.
