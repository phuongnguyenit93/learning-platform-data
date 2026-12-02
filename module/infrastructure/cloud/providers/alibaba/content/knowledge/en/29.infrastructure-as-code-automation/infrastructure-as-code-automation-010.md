# CloudOps Orchestration Service và tự động hóa runbook trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng, triển khai và vận hành hệ thống trên Alibaba Cloud: tài khoản và RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless, sự kiện, giám sát, chi phí và bảo mật. Chương **IaC và tự động hóa** đi tiếp một bước: biến các thao tác vận hành lặp lại thành **quy trình có thể mô tả bằng mã, kiểm tra, phê duyệt, thực thi và truy vết**.

Bài này tập trung vào **CloudOps Orchestration Service (OOS)** và **tự động hóa runbook**. OOS là dịch vụ điều phối tác vụ vận hành trên Alibaba Cloud, trước đây còn được gọi là Operation Orchestration Service trong một số tài liệu cũ. OOS cung cấp template YAML/JSON để định nghĩa các bước gọi API, chạy lệnh, kiểm tra trạng thái, chờ, rẽ nhánh, phê duyệt và gọi template con.

Sau bài học, người học có thể:

1. Phân biệt **runbook**, **Operations as Code**, **OOS**, **Resource Orchestration Service (ROS)** và Terraform.
2. Hiểu các khái niệm **template, task, action, execution, task execution, input/output, RAM role**.
3. Tạo và chạy template OOS chỉ đọc để truy vấn các ECS instances; xem kết quả và lịch sử thực thi.
4. Thiết kế runbook vận hành an toàn có **precondition, approval, timeout/retry, idempotency, hậu kiểm và phương án khôi phục**.
5. Nhận diện cách kích hoạt bằng tay, bằng lịch, bởi sự kiện/cảnh báo và tác vụ hàng loạt.
6. Quản lý phiên bản template, phân quyền, log, chi phí, concurrency và các giới hạn vận hành.

**Tình huống xuyên suốt:** nền tảng bán hàng có `order-service` Spring Boot chạy trên ECS/ACK, dùng RDS MySQL và OSS. Đội vận hành cần truy vấn tình trạng các ECS, kiểm tra disk usage, dừng các ECS thử nghiệm ngoài giờ, thu thập thông tin khi có sự cố và chuẩn hóa quy trình phản ứng. Những tác vụ này dễ sai nếu mỗi kỹ sư gõ lệnh thủ công trên nhiều tài khoản hoặc region.

## 2. Runbook là gì? OOS đóng vai trò nào?

**Runbook** là tài liệu ghi rõ *khi nào* cần xử lý một tình huống, *ai* được thực hiện, *điều kiện trước*, *các bước*, *cách xác minh*, *điều kiện dừng* và *cách khôi phục*. Một runbook chỉ ghi “restart server rồi kiểm tra lại” vẫn thiếu nhiều thông tin để vận hành an toàn.

**Automation runbook** chuyển các phần có thể tự động hóa thành những tác vụ được hệ thống thực thi có kiểm soát. Với OOS, mã mô tả runbook là **template**; mỗi lần chạy sinh một **execution**, và từng bước có kết quả riêng.

| Thành phần | Trách nhiệm chính | Ví dụ trong hệ thống bán hàng |
| --- | --- | --- |
| **OOS** | Điều phối tác vụ và luồng vận hành | Khi alarm xảy ra, truy vấn ECS, dừng ở bước approval, chạy kiểm tra sức khỏe |
| **ROS (Resource Orchestration Service)** | Khai báo, triển khai và quản lý vòng đời tài nguyên qua stack | Tạo VPC, vSwitch, ALB, ECS, RDS bằng infrastructure template |
| **Terraform Alibaba Cloud Provider** | IaC đa nhà cung cấp, state/plan/apply | Quản lý cấu hình cơ sở hạ tầng từ Git và pipeline |
| **CloudMonitor / ARMS** | Thu thập metrics, traces và cảnh báo | Báo p95 API tăng, CPU ECS vượt baseline |
| **EventBridge** | Định tuyến sự kiện theo quy tắc | Nhận system event và tạo OpsItem/kích hoạt workflow phù hợp |
| **Cloud Assistant** | Thực thi lệnh bên trong ECS | Chạy script kiểm tra ổ đĩa hoặc dịch vụ Java |
| **ActionTrail / SLS** | Lưu bằng chứng hoạt động và log | Ai đã chạy, API nào thay đổi, kết quả ra sao |
| **RAM / STS** | Kiểm soát quyền OOS gọi API và truy cập tài nguyên | Role chỉ có `ecs:DescribeInstances` đối với runbook kiểm kê |

**OOS và ROS bổ sung cho nhau.** ROS/Terraform phù hợp định nghĩa tài nguyên cần tồn tại (*desired state*). OOS phù hợp quy trình vận hành nhiều bước có nhánh, thời gian chờ, phê duyệt hoặc điều kiện từ cảnh báo. OOS có thể gọi API ROS để tạo một stack, nhưng thực thi OOS **không tự cung cấp** state reconciliation, drift management hoặc rollback giống ROS/Terraform.

### 2.1. Ví dụ runbook có đầy đủ vòng đời

```text
Tên: Kiểm tra lỗi order-service chạy trên ECS
Trigger: cảnh báo lỗi 5xx tăng trong 5 phút
Đầu vào: environment, regionId, instanceId, alarmId
Tiền điều kiện: instance thuộc đúng environment, instance đang Running
Bước 1: DescribeInstances -> xác nhận tài nguyên, tag và trạng thái
Bước 2: Cloud Assistant -> lấy thông tin runtime/log được phép
Bước 3: Đối chiếu ARMS/CloudMonitor -> xác định nguyên nhân có thể
Bước 4: Yêu cầu approval nếu cần restart
Bước 5: Restart có kiểm soát -> chờ instance/service healthy
Bước 6: Hậu kiểm latency/error rate và tạo OpsItem/báo cáo
Điều kiện dừng: sai target, thiếu quyền, vượt timeout, health check không đạt
Khôi phục: rollback ứng dụng hoặc cô lập instance theo playbook riêng
Bằng chứng: executionId, task outputs, ActionTrail, metrics trước/sau
```

Runbook mẫu này là **thiết kế quy trình**, không phải template có thể chạy nguyên xi. Mỗi bước cần được ánh xạ sang action/API cụ thể và quyền phù hợp.

## 3. Kiến trúc OOS và luồng thực thi

```mermaid
flowchart TD
  Trigger{"Điều kiện khởi chạy"} --> Manual["Người vận hành / API / CI pipeline"]
  Trigger --> Timer["Lịch định kỳ"]
  Trigger --> Event["Sự kiện / cảnh báo"]
  Manual --> OOS["OOS Execution Engine"]
  Timer --> OOS
  Event --> OOS
  Template["Versioned OOS Template YAML/JSON"] --> OOS
  Role["RAM Role / temporary permissions"] --> OOS
  OOS --> Check["Precheck: Describe/CheckFor/WaitFor"]
  Check --> Approval{"Approval nếu thao tác rủi ro"}
  Approval --> Action["ECS / RDS / OSS / ROS / Cloud Assistant"]
  Action --> Verify["Post-check / Outputs"]
  Verify --> Result["Execution status / Task details"]
  Result --> Logs["OOS Console / ActionTrail / Alert / OpsItem"]
```

Phân biệt:

- **Template:** đặc tả ở dạng YAML/JSON, không tự tác động vào tài nguyên khi chỉ được lưu.
- **Task:** một bước được đặt tên trong template, ví dụ `describeInstances`.
- **Action:** thao tác nguyên tử hoặc thao tác đóng gói, có tên như `ACS::ExecuteAPI`, `ACS::WaitFor`, `ACS::ECS::RunCommand` hoặc `ACS::Approve`.
- **Execution:** một lần chạy template với **template version, input parameters và execution context** cụ thể.
- **Task execution:** việc chạy một bước, có input, output và trạng thái riêng; có thể có child executions khi dùng trigger, loop hoặc template con.

Một execution có thể thành công, thất bại, bị hủy hoặc ở trạng thái chờ, tùy luồng tác vụ. Với trigger theo lịch, execution cha có thể ở trạng thái `Waiting` chờ chu kỳ sau, trong khi các child executions chạy tác vụ thực tế.

### 3.1. Phân loại actions

| Nhóm | Ví dụ | Dùng để làm gì |
| --- | --- | --- |
| **API actions** | `ACS::ExecuteAPI`, `ACS::WaitFor`, `ACS::CheckFor` | Gọi API cloud, chờ/kịp kiểm tra một điều kiện |
| **Cloud product actions** | `ACS::ECS::RunCommand`, `ACS::ECS::RunInstances` | Đóng gói nghiệp vụ cụ thể, có kiểm tra kết quả theo action |
| **Trigger** | `ACS::TimerTrigger` | Kích hoạt tác vụ theo cron, một thời điểm hoặc chu kỳ |
| **Control** | `ACS::Approve`, điều kiện `When`, `OnError` | Dừng để phê duyệt, rẽ nhánh và xử lý ngoại lệ |
| **Embedding** | `ACS::Template` | Gọi template con tái sử dụng |
| **Loop/batch** | `Loop.Items` và `Loop.RateControl` | Chạy theo danh sách target, giới hạn song song/lỗi |

Tên action thường bắt đầu bằng `ACS::`; tên cloud product action có dạng `ACS::<ProductCode>::<ActionName>`. **Không suy ra thuộc tính của hai action chỉ từ tên giống nhau**: một action có thể dùng `instanceId` viết thường trong khi API `DescribeInstances` dùng `InstanceIds`; tra đúng action reference.

## 4. Cấu trúc một OOS template

OOS sử dụng schema được nhận diện bằng:

```yaml
FormatVersion: OOS-2019-06-01
Description: "Mô tả runbook"
Parameters: {}
RamRole: "TenRamRoleNeuCan"
Tasks: []
Outputs: {}
```

Đây là **khung minh họa**, chưa phải workflow hữu ích. Template thông thường gồm:

| Trường | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `FormatVersion` | Phiên bản schema của template | Giá trị thường dùng `OOS-2019-06-01` |
| `Description` | Mục tiêu và tác động của automation | Viết rõ có thay đổi resource hay không |
| `Parameters` | Đầu vào có thể dùng lại | Types như `String`, `Number`, `Boolean`, `List`, `Json`; validate input |
| `RamRole` | Role mà OOS assume để gọi API | Có thể cố định, tham số hoặc bỏ trống tùy trường hợp |
| `Tasks` | Danh sách các bước | Có `Name`, `Action`, `Properties`, output và flow control |
| `Outputs` | Giá trị cần trả từ toàn execution | Cho phép xem kết quả mà không đọc mọi task |
| `Conditions` / `When` | Thực thi có điều kiện | Tránh tác động nhầm resource/nhầm môi trường |

Tài liệu authoring khuyến nghị thứ tự `FormatVersion → Description → Parameters → RamRole → Tasks → Outputs`, thụt đầu dòng hai dấu cách và dùng tên nhất quán. Với selector từ API response, `ValueSelector` trích giá trị bằng cú pháp gần với JQ; tránh đặt dấu chấm đầu selector khi không cần.

### 4.1. Tham số và pseudo parameters

OOS tham chiếu input bằng cú pháp `'{{ parameterName }}'`. Tham chiếu output của task theo dạng `'{{ taskName.outputName }}'`. Pseudo parameters hữu ích:

- `{{ ACS::RegionId }}` – region của execution.
- `{{ ACS::ExecutionId }}` – execution ID duy nhất để đối chiếu log.
- `{{ ACS::CurrentUTCTime }}` – thời gian UTC hiện tại của execution.
- `{{ ACS::TaskLoopItem }}` – phần tử đang xử lý trong loop.

Đây là **giá trị OOS render lúc thực thi**, không phải biến Terraform, Bash hoặc Spring Expression Language. Trong YAML nên bọc biểu thức bằng dấu nháy để tránh parser hiểu khác.

## 5. Thực hành 1 – Runbook chỉ đọc: kiểm kê ECS theo trạng thái

Đây là ví dụ khởi đầu vì **không tạo/xóa/dừng/restart instance**, dễ phân biệt lỗi schema, region và permission. Mục tiêu: lấy danh sách ECS instance IDs theo `status` trong một region.

### 5.1. Template YAML hoàn chỉnh

```yaml
FormatVersion: OOS-2019-06-01
Description: "Read-only ECS inventory by status"
Parameters:
  regionId:
    Description: "Alibaba Cloud region ID"
    Type: String
    Default: '{{ ACS::RegionId }}'
  status:
    Description: "ECS instance status to query"
    Type: String
    Default: Running
    AllowedValues:
      - Running
      - Stopped
Tasks:
  - Name: describeInstances
    Action: ACS::ExecuteAPI
    Description: "Query ECS instances, no mutation"
    Properties:
      Service: ECS
      API: DescribeInstances
      Parameters:
        RegionId: '{{ regionId }}'
        Status: '{{ status }}'
    Outputs:
      instanceIds:
        Type: List
        ValueSelector: 'Instances.Instance[].InstanceId'
Outputs:
  instanceIds:
    Type: List
    Value: '{{ describeInstances.instanceIds }}'
```

Đây là cú pháp dựa trên ví dụ chính thức của **Common action properties**: `ACS::ExecuteAPI` nhận `Service`, `API` và `Parameters`; output của task có `Type`, `ValueSelector`; output toàn template tham chiếu task output. `AllowedValues` giới hạn input lab ở hai trạng thái để giảm lỗi nhập; trong môi trường thật có thể mở rộng theo API ECS.

**Giải thích cách hoạt động:**

1. Người vận hành chọn region và `status` hoặc dùng default.
2. OOS dùng quyền của người tạo execution hoặc role được cấu hình để gọi `ecs:DescribeInstances`.
3. API ECS trả về danh sách và các trường metadata.
4. `ValueSelector` lấy `Instances.Instance[].InstanceId` và đưa vào `describeInstances.instanceIds`.
5. `Outputs.instanceIds` làm kết quả hiển thị của execution.

**Giới hạn của ví dụ:** ECS API có phân trang. Với account có nhiều instance, một lần gọi `DescribeInstances` có thể chỉ trả **một trang**; danh sách output không được coi là inventory toàn tài khoản. Muốn kiểm kê toàn bộ cần xử lý pagination (page number/page size hoặc next token theo API), nhiều regions và resource groups; xác định rate limits trước khi chạy diện rộng.

### 5.2. Tạo template trong console

Theo tài liệu giao diện cập nhật 2026:

1. Đăng nhập **CloudOps Orchestration Service (OOS) Console** ở region mục tiêu.
2. Vào **Automated Task → Custom Template → Create Template**.
3. Chọn editor mặc định (process configuration) hoặc chuyển **YAML/JSON editor** và dán template.
4. Kiểm tra cú pháp, đặt tên như `My-ECS-ReadOnly-Inventory`, mô tả rõ `read-only`.
5. Lưu template; tại template chọn **Create an execution / Execute**.
6. Nhập regionId và status; xem quyền thực thi được hiển thị, sau đó khởi tạo execution.
7. Mở execution để xem **task input, task output, trạng thái và execution ID**.

Với template không có `RamRole`, OOS có thể dùng **temporary permissions** của người tạo execution. Người đó cần có quyền đọc ECS tương ứng. Với lịch/event hoặc delegated execution cần quyền tồn tại lâu hơn, nên chỉ định RAM role phù hợp.

### 5.3. Tiêu chí xác minh

| Kiểm tra | Kết quả kỳ vọng | Nếu không đạt |
| --- | --- | --- |
| Template được chấp nhận | Không có lỗi syntax/schema | Kiểm tra `FormatVersion`, thụt đầu dòng, tên action |
| Execution chạy | Có execution ID và task `describeInstances` | Kiểm tra role/permission và region |
| Task thành công | API `DescribeInstances` được gọi | Kiểm tra `ecs:DescribeInstances` hoặc parameter |
| Output trả danh sách | `instanceIds` là List; có thể rỗng | Region, trạng thái, tài nguyên thật, pagination |
| Không thay resource | Không có Stop/Delete/Restart/RunCommand trong template | Xem task và ActionTrail để kiểm tra |
| Có dấu vết | Tìm execution ID, thời gian, người tạo | Xem OOS Console và ActionTrail |

**Đừng suy ra "output rỗng" là runbook lỗi.** Có thể ở region đó không có instance tương ứng, hoặc kết quả được phân trang. So sánh với ECS Console ở cùng account/region và điều kiện query.

## 6. Thực hành 2 – Chạy lệnh chẩn đoán an toàn trên ECS

Với ứng dụng Java/Spring Boot trên ECS, có thể dùng **Cloud Assistant** thông qua `ACS::ECS::RunCommand` để lấy tình trạng hệ thống mà không mở SSH công khai. Ví dụ chỉ chạy lệnh đọc trên **ECS Linux thuộc môi trường lab**.

### 6.1. Điều kiện trước

- ECS đang `Running`, thuộc đúng region/account và có Cloud Assistant Agent hoạt động.
- Execution identity/OOS RAM role có quyền gọi các API cần thiết như RunCommand và đọc kết quả theo chính sách.
- Người vận hành đã xác minh instance ID chính xác, có quyền trên host và đồng ý với loại lệnh.
- Script không in secrets, không đọc file chứa dữ liệu khách hàng, không sửa cấu hình hoặc khởi động lại dịch vụ.

### 6.2. Mẫu OOS RunCommand

```yaml
FormatVersion: OOS-2019-06-01
Description: "Inspect Linux ECS host without changing configuration"
Parameters:
  regionId:
    Type: String
    Default: '{{ ACS::RegionId }}'
  instanceId:
    Description: "Lab ECS instance ID"
    Type: String
  oosRoleName:
    Description: "Pre-created OOS RAM role with minimum required permissions"
    Type: String
RamRole: '{{ oosRoleName }}'
Tasks:
  - Name: inspectHost
    Action: ACS::ECS::RunCommand
    Description: "Read-only host diagnostics through Cloud Assistant"
    Properties:
      regionId: '{{ regionId }}'
      instanceId: '{{ instanceId }}'
      commandType: RunShellScript
      commandContent: |
        uname -a
        df -h /
        uptime
      timeout: 120
    Outputs:
      commandOutput:
        Type: String
        ValueSelector: invocationOutput
Outputs:
  commandOutput:
    Type: String
    Value: '{{ inspectHost.commandOutput }}'
```

Đối với cloud product action `ACS::ECS::RunCommand`, các tên property như `regionId`, `instanceId`, `commandContent` và `commandType` **viết thường** theo action reference, khác kiểu viết của `ECS RunCommand OpenAPI`. Đừng đổi máy móc thành `InstanceIds` nếu đang dùng action này.

Mẫu trên thực thi lệnh thật khi bạn tạo execution; chỉ chạy trên ECS lab được phép. Các lệnh `uname`, `df` và `uptime` chỉ lấy thông tin máy, tuy nhiên kết quả vẫn có thể chứa hostname/chi tiết hạ tầng, cần hạn chế quyền xem outputs.

### 6.3. Khác biệt giữa "gửi lệnh" và "lệnh hoàn tất"

Nếu dùng `ACS::ExecuteAPI` gọi trực tiếp `ECS RunCommand`, API thành công có thể chỉ có nghĩa **lệnh đã được gửi**. Cần lấy `InvokeId`, chờ `DescribeInvocations` cho biết trạng thái hoàn tất, rồi đọc `DescribeInvocationResults` và mã thoát. Cloud product action `ACS::ECS::RunCommand` đóng gói nhiều chi tiết này cho use case phổ biến.

Một runbook chất lượng cần kiểm tra **kết quả tác vụ**, không mặc định mọi API response 200 là thành công của lệnh trong guest OS.

## 7. Runbook thay đổi trạng thái: bước kiểm tra và phê duyệt

Những thao tác như **stop/start ECS**, **restart Java service**, **modify RDS**, **đổi security group**, **xóa snapshot** hoặc **tạo tài nguyên tính phí** có ảnh hưởng thật. Cần thêm các hàng rào:

1. **Precheck:** xác minh environment, tag, instance ID, region, owner, maintenance window, service health và backup.
2. **Human approval:** yêu cầu người có thẩm quyền duyệt resource, thao tác và ảnh hưởng dự kiến.
3. **Execute:** gọi action có scope chính xác, giới hạn số target và concurrency.
4. **Postcheck:** chờ trạng thái dự kiến, health check ứng dụng, kiểm tra lỗi và chi phí.
5. **Compensation/rollback:** được thiết kế riêng theo thao tác; không kỳ vọng execution engine tự hoàn tác mọi side effect.
6. **Evidence:** lưu input đã che secrets, executionId, approvals, outputs và thay đổi trên ActionTrail.

### 7.1. ACS::Approve hoạt động thế nào?

`ACS::Approve` là **control action**. Khi đến bước này, OOS chuyển execution sang trạng thái **Waiting**, thông báo cho approvers theo kênh đã cấu hình, rồi chỉ tiếp tục nếu đủ số người duyệt. Nếu bị từ chối, execution bị dừng và chuyển trạng thái `Canceled` theo tài liệu. Đây là kiểm soát quan trọng khi runbook có thể xóa tài nguyên hoặc làm gián đoạn sản xuất.

Ví dụ **đoạn cấu hình minh họa**, chưa phải template chạy được vì notification endpoint và các task còn lại phải được cung cấp:

```yaml
Tasks:
  - Name: approveRestart
    Action: ACS::Approve
    Description: "Approve restart after reviewing target and impact"
    Properties:
      Approvers:
        - ops-approver
      MinRequiredApprovals: 1
      NotifyType: WebHook
      WebHook:
        URI: https://example.invalid/replace-with-approved-webhook
        Headers:
          Content-Type: application/json
        Content:
          msgtype: text
          text:
            content: "Please review the OOS execution before approving"
```

Tài liệu `ACS::Approve` có mẫu webhook, bao gồm các trường khác để định dạng thông báo. Cần thay placeholder bằng endpoint tin cậy theo chính sách tổ chức; **không đặt webhook token vào Git**, không in thông tin nhạy cảm trong notification và không coi mẫu minh họa này là cấu hình production. Ngoài approve qua webhook, hãy dùng đúng phương thức/kênh mà phiên bản OOS và tổ chức hỗ trợ.

### 7.2. Vì sao phải có precheck và hậu kiểm?

Giả sử một execution cố restart ECS `i-abc`. Một kỹ sư nhập sai ID nhưng `StopInstance` vẫn thành công với instance khác. Approval mà chỉ hỏi “Bạn muốn restart không?” là không đủ. Màn hình phê duyệt cần thể hiện:

- Tên ứng dụng, instance ID, resource group, region, owner và môi trường.
- Trạng thái và các tag xác nhận đây là **staging**, không phải production.
- Tác động dự kiến đến ALB, Auto Scaling, RDS, phiên người dùng và SLA.
- Backup/health check, điều kiện dừng và rollback.
- Change ticket và lý do thao tác.

**Hậu kiểm** phải đo giá trị nghiệp vụ (API 5xx, p95 latency, traffic), không chỉ `InstanceStatus = Running`. Máy chạy nhưng `order-service` vẫn lỗi 500 thì mục tiêu runbook chưa đạt.

## 8. Lập lịch bằng ACS::TimerTrigger

OOS có `ACS::TimerTrigger` hỗ trợ các kiểu lịch **`cron`**, **`at`**, **`rate`**. Lưu ý chính:

- Trigger phải là **task đầu tiên** trong `Tasks`.
- Một template có tối đa **một trigger action** theo tài liệu.
- Không đặt trigger action trong **nested/child template**.
- `EndDate` là trường bắt buộc; kiểm tra mốc thời gian UTC và timezone.
- Với cron, mặc định timezone **UTC** nếu không chỉ định. Không nhập giờ Việt Nam với giả định OOS tự dùng `Asia/Ho_Chi_Minh`.
- Execution cha giữ trạng thái `Waiting`, mỗi lần kích hoạt có child execution chạy các task tiếp theo. Tới `EndDate`, parent ngừng đợi và kết thúc theo cơ chế trigger.

### 8.1. Mẫu lịch kiểm kê ECS chỉ đọc

```yaml
FormatVersion: OOS-2019-06-01
Description: "Scheduled read-only ECS inventory"
Parameters:
  regionId:
    Type: String
    Default: '{{ ACS::RegionId }}'
  endDateUtc:
    Type: String
    Description: "UTC ISO8601 end date, later than execution start"
RamRole: "OOSInventoryReadOnlyRole"
Tasks:
  - Name: timer
    Action: ACS::TimerTrigger
    Description: "Run inventory every 30 minutes until end date"
    Properties:
      Type: rate
      Expression: "30 minutes"
      EndDate: '{{ endDateUtc }}'
  - Name: queryEcs
    Action: ACS::ExecuteAPI
    Properties:
      Service: ECS
      API: DescribeInstances
      Parameters:
        RegionId: '{{ regionId }}'
        Status: Running
    Outputs:
      instanceIds:
        Type: List
        ValueSelector: 'Instances.Instance[].InstanceId'
Outputs:
  instanceIds:
    Type: List
    Value: '{{ queryEcs.instanceIds }}'
```

**Điều kiện để chạy:** role `OOSInventoryReadOnlyRole` phải được tạo trước, trust policy cho phép OOS assume role và chỉ cấp quyền cần thiết (`ecs:DescribeInstances`). Tham số `endDateUtc` phải được nhập bằng ngày UTC hợp lệ trong tương lai, ví dụ một thời điểm thử nghiệm sau lúc tạo execution. Mẫu dùng API đọc để có thể quan sát scheduler mà không tác động trạng thái ECS.

**Nếu thật sự cần dừng instance dev theo lịch:** ưu tiên xem public template `ACS-ECS-ScheduleToStartAndStopInstances`, sử dụng tag/resource selectors rõ ràng, chống dừng production, approval phù hợp, downtime window và quy định tiết kiệm chi phí. Việc stop ECS không đồng nghĩa ngừng mọi loại phí như cloud disk/EIP/snapshot.

## 9. Tự động hóa theo sự kiện và cảnh báo

Các trường hợp thường gặp:

- **CloudMonitor alarm:** khi phát hiện lỗi hoặc ngưỡng bất thường, tạo sự kiện/điều phối xử lý.
- **ECS system event:** instance scheduled maintenance hoặc unexpected restart.
- **Cloud Config compliance:** SG bị mở public, bucket mất cấu hình encryption hoặc tài nguyên sai chính sách.
- **ARMS APM:** latency/error rate của Spring Boot vượt SLO.
- **EventBridge:** định tuyến event đến hệ thống tạo OpsItem hoặc workflow phù hợp.

### 9.1. Phân biệt OpsItem và execution

**Operation Center (OOS)** có đối tượng **OpsItem**: công việc vận hành cần theo dõi/điều tra. Theo tài liệu 2026, default rules hoặc custom EventBridge rules có thể tự tạo OpsItems khi sự kiện phù hợp xuất hiện. Người vận hành có thể xem OpsItem và khởi chạy OOS template để khắc phục.

**OpsItem không có nghĩa một script khắc phục đã được thực thi.** Chuỗi có thể là:

```mermaid
sequenceDiagram
  participant Monitor as CloudMonitor / Cloud Config
  participant EB as EventBridge
  participant Center as OOS Operation Center
  participant Human as Operator
  participant Exec as OOS Execution
  Monitor->>EB: Alarm / resource event
  EB->>Center: Tạo OpsItem theo rule
  Center->>Human: Thông báo vấn đề
  Human->>Center: Kiểm tra tài nguyên và blast radius
  Human->>Exec: Start approved runbook
  Exec-->>Center: Execution result, validation evidence
```

Nếu mục tiêu là **tự khắc phục**, có thể dùng public OOS template `ACS-OOS-ExecuteTemplateByAlarm` hoặc `ACS-OOS-ExecuteTemplateBySystemEvent` khi kịch bản sản phẩm hỗ trợ. Vẫn phải kiểm tra filtering, IAM, approval, vòng lặp sự kiện và khả năng rollback. Một sự kiện không nên vô điều kiện kích hoạt restart hàng loạt máy chủ.

### 9.2. Chống vòng lặp remediation

Khi tự restart một instance có CPU cao:

1. Alarm có thể lặp lại trong lúc instance chưa healthy.
2. Nhiều execution cùng hành động trên một resource có thể gây ngắt dịch vụ liên tục.
3. Nếu sự cố gốc là DB connection pool hoặc một downstream chậm, restart ECS có thể chỉ che giấu triệu chứng.

Giảm rủi ro bằng **dedup theo alarm/resource**, cooldown, giới hạn số lần xử lý trong thời gian nhất định, lock/idempotency bên ngoài OOS khi cần, và yêu cầu người duyệt sau N lần thất bại. Đánh dấu OpsItem đã được xử lý chỉ khi hậu kiểm nghiệp vụ đạt.

## 10. Batch operations, loop và template con

### 10.1. Xử lý nhiều ECS

OOS cung cấp public template **`ACS-ECS-BulkyRunCommand`** và cơ chế `ACS::SelectTargets` + `Loop.Items` + `RateControl` để chạy cùng công việc trên nhiều ECS.

Ví dụ **phần loop minh họa**:

```yaml
- Name: runOnEachInstance
  Action: ACS::ECS::RunCommand
  Properties:
    instanceId: '{{ ACS::TaskLoopItem }}'
    commandType: RunShellScript
    commandContent: "uptime"
  Loop:
    Items: '{{ selectTargets.instanceIds }}'
    RateControl:
      Mode: Concurrency
      Concurrency: 3
      MaxErrors: 0
```

Đoạn này là một **task fragment**; nó thiếu template, định nghĩa task `selectTargets`, role, region và các bước hậu kiểm. Nếu dùng trong template thật, tham khảo action/loop schema và chuẩn hóa output. Với multi-instance, hãy dùng selector theo tag/environment và **giới hạn concurrency** để tránh cùng lúc restart toàn bộ service pool.

Giới hạn lỗi `MaxErrors` có thể làm quá trình batch dừng sớm, nhưng **không tự đảo ngược các task đã thành công**. Cần thiết kế compensation riêng nếu thao tác có tác dụng phụ.

### 10.2. Tái sử dụng bằng ACS::Template

Một hệ thống lớn có thể có các runbook con chuẩn hóa:

- `InspectEcsHost` – thu thập chỉ số từ ECS.
- `VerifyRdsConnectivity` – kiểm tra kết nối DB có kiểm soát.
- `NotifyChangeOwner` – thông báo người chịu trách nhiệm.
- `WaitForAppHealth` – chờ health endpoint về bình thường.
- `RestoreFromSnapshot` – tác vụ khôi phục yêu cầu phê duyệt.

Một parent template có thể gọi child template:

```yaml
Tasks:
  - Name: inspectHost
    Action: ACS::Template
    Properties:
      TemplateName: My-ECS-InspectHost
      TemplateVersion: v2
      Parameters:
        instanceId: '{{ instanceId }}'
        regionId: '{{ regionId }}'
```

Đoạn trên là **fragment**; `My-ECS-InspectHost` và version `v2` phải tồn tại. Theo tài liệu OOS, template không được tự embed chính mình, không được tạo vòng phụ thuộc và độ sâu nested tối đa **ba lớp**; việc embed cloud product action cũng được tính theo quy định. **Pin version** trong parent để tránh tự động nhận thay đổi từ child mới nhất ngoài ý muốn.

## 11. Phân quyền an toàn: RAM, STS và GenerateExecutionPolicy

OOS cần quyền để gọi API các dịch vụ Alibaba Cloud. Theo tài liệu `RamRole`:

- OOS **không mặc nhiên có quyền** với ECS/RDS/OSS.
- Nếu không chỉ định `RamRole`, OOS có thể dùng **temporary permissions** của execution creator theo điều kiện.
- `RamRole` gắn vào template cho phép OOS assume role và thực thi bằng quyền được cấp cho role.
- Runbook có lịch, trigger hoặc delegated execution nên sử dụng **RAM role ổn định** để không phụ thuộc tuổi thọ token tạm.
- Quyền **tạo/sửa template**, **khởi chạy execution** và **thực hiện API cloud** là các năng lực tách biệt.

### 11.1. Ba vai trò cần phân biệt

| Principal | Ví dụ quyền | Rủi ro khi cấp quá rộng |
| --- | --- | --- |
| **Template author** | Tạo/cập nhật custom template OOS theo phạm vi | Sửa template đang được production gọi |
| **Execution creator/operator** | Start/List/Get/Cancel execution được cho phép | Chạy template đụng nhầm production |
| **OOS execution role** | `ecs:DescribeInstances`, `ecs:RunCommand` ở scope cần thiết | OOS bị lợi dụng để truy cập/xóa tất cả tài nguyên |

Với fixed `RamRole`, cần bảo vệ cả **quyền sửa template** và **quyền pass/assume role**, tránh việc người dùng có quyền chỉnh template biến một role mạnh thành công cụ gọi API tùy ý.

### 11.2. Lập quyền tối thiểu

1. Đọc action/API mà mỗi task sẽ gọi.
2. Dùng **`GenerateExecutionPolicy`** để nhận gợi ý các permissions cần cho template.
3. Giới hạn resource ARN, region, tag, account và actions khi dịch vụ hỗ trợ.
4. Tạo **RAM role** tin cậy OOS, gắn policy tùy chỉnh đã review.
5. Cho phép operator tạo execution ở phạm vi cần thiết; không cấp `AdministratorAccess` làm mặc định.
6. Test role ở staging với resource hợp lệ và resource không thuộc scope: thao tác ngoài scope phải bị từ chối.
7. Audit mọi thay đổi role policy, template và execution.

Ví dụ ý tưởng phân quyền cho runbook **kiểm kê** là chỉ cần `ecs:DescribeInstances`. Với runbook chẩn đoán Cloud Assistant còn cần RunCommand/DescribeInvocations/DescribeInvocationResults; lưu ý một số API chỉ hỗ trợ resource scope `*`, nên kết hợp filter ở template và guardrails ở account/tag khi cần.

### 11.3. Bí mật và dữ liệu đầu ra

Không truyền password RDS, private key hoặc webhook token bằng tham số String thông thường nếu giá trị có thể xuất hiện trong execution input/output, log hoặc template history. Khi workflow cần secret, dùng cơ chế quản lý bí mật phù hợp như **Secrets Manager**, identity role và chính sách giới hạn truy cập; tránh in environment variables hoặc output lệnh chứa credential.

Nếu dùng `ACS::ECS::RunCommand`, người xem execution output có thể đọc thông tin in ra từ guest OS. Hãy giảm cấp quyền, mask log và giữ output tối thiểu cần cho chẩn đoán.

## 12. Điều khiển lỗi, timeout, idempotency và rollback

Một runbook có ảnh hưởng production cần trả lời ít nhất bốn câu hỏi: *đã chạy tới bước nào, lỗi gì, có thể chạy lại an toàn không, và làm sao khôi phục?*

### 12.1. Điều khiển lỗi ở task

Các thuộc tính thường dùng:

- `OnError: ACS::END` – dừng execution khi task thất bại (mặc định).
- `OnError: otherTaskName` – rẽ tới task xử lý lỗi/khôi phục.
- `OnSuccess: ACS::NEXT` – sang task tiếp theo (mặc định).
- `OnSuccess: ACS::END` – kết thúc ngay sau khi task thành công.
- `OnCancel` – định tuyến khi task bị hủy.
- `IsCritical` – ảnh hưởng việc xác định trạng thái chung của execution; cần thận trọng khi đặt `false`.
- `Retries`, `RetryInterval` hoặc thuộc tính tương ứng theo action – thử lại có giới hạn, không áp máy móc.
- `ACS::WaitFor` – chờ API trả trạng thái mong đợi, có timeout và điều kiện thất bại.

**Lưu ý:** `OnError: ACS::NEXT` làm workflow đi tiếp sau lỗi; không nên dùng để che lỗi ở bước kiểm tra quyền, snapshot hoặc health check. Nếu một bước không thể bỏ qua, giữ `IsCritical: true` và dừng execution.

### 12.2. Idempotency: thử lại không nhân đôi tác động

Giả sử một task tạo snapshot đã được ECS chấp nhận nhưng OOS bị timeout trước khi ghi output. Nếu chạy lại `CreateSnapshot` vô điều kiện, có thể tạo **hai snapshot**. Tương tự, task gửi thông báo hoặc tạo instance có thể tạo tài nguyên trùng.

Thiết kế thường dùng:

1. **Read before write:** kiểm tra resource đã ở trạng thái mong muốn chưa.
2. **Stable identity:** truyền idempotency token/client token nếu API hỗ trợ, hoặc dùng resource tag/deterministic name khi hợp lệ.
3. **Check after failure:** truy vấn lại trạng thái thay vì lập tức gửi yêu cầu lần hai.
4. **Bounded retries:** giới hạn số lần, interval và xử lý lỗi không thể khôi phục.
5. **Concurrency guard:** đảm bảo hai executions không cùng mutate một resource ngoài chủ đích.
6. **Cleanup/compensation:** xóa tài nguyên thử nghiệm sau khi đã xác minh không cần; không tự động xóa backup đang có giá trị.

### 12.3. Ví dụ khung xử lý lỗi

```mermaid
flowchart TD
  A["Start execution"] --> B["Describe target + check tags"]
  B --> C{"Đúng scope/healthy prerequisites?"}
  C -->|Không| Stop["Stop, báo lỗi và giữ bằng chứng"]
  C -->|Có| D{"Cần approval?"}
  D -->|Có| Approve["Wait for ACS::Approve"]
  D -->|Không| Act["Execute action"]
  Approve --> Act
  Act --> Verify["WaitFor / CheckFor / app health check"]
  Verify --> V{"Hậu kiểm đạt?"}
  V -->|Có| Done["Success + output/audit"]
  V -->|Không| Compensate["Rollback/compensation theo playbook riêng"]
  Compensate --> Stop
```

**Rollback không mặc định:** hủy execution không tự quay ngược mọi API đã thực thi. Nếu chạy `StopInstances` thành công rồi hậu kiểm lỗi, cancel execution không khởi động lại máy. Từng tác vụ cần compensation riêng có điều kiện, có thể cần operator duyệt.

## 13. Tổ chức OOS theo Operations as Code

OOS phù hợp quy trình **Ops as Code** khi template được quản lý giống source code:

```text
Git repository (ví dụ, chỉ là cấu trúc khuyến nghị)
  ops/
    oos/
      ecs-read-only-inventory.yaml
      ecs-host-inspection.yaml
      rds-incident-triage.yaml
      README-with-runbook-contract.md
      sample-parameters/
        staging.json
        production.json
      changelog/
        operations.md
```

Đây là cấu trúc quản trị gợi ý, **không phải layout bắt buộc của OOS**.

### 13.1. Quy trình review và phát hành

1. Author viết template YAML/JSON trong Git, mô tả đầu vào/đầu ra, side effects và yêu cầu quyền.
2. Kiểm tra cú pháp YAML, schema OOS, tên action và properties; xem diff để nhận biết API mutate.
3. Review security: permission scope, secrets, resource selectors, approval, timeout, retries và compensation.
4. Tạo/chỉnh template trong staging, chạy bằng sandbox ECS/RDS/OSS; kiểm thử success/failure/cancel.
5. Tạo **template version** có thể truy vết; triển khai production bằng version đã chấp thuận.
6. Tách permissions cho template author, operator và execution role; yêu cầu change ticket cho runbook mutation.
7. Theo dõi failed executions, ActionTrail và thông số hệ thống; review định kỳ khi API/action thay đổi.

**Không chạy thẳng template lấy từ Internet trên tài khoản production** khi chưa đọc toàn bộ Tasks và quyền yêu cầu. Public templates của Alibaba Cloud tiện để tham khảo, nhưng vẫn cần xem parameters, implicit API calls và blast radius.

### 13.2. Kết hợp với ROS và Terraform

Dùng **ROS/Terraform** tạo hạ tầng ổn định như VPC, ECS, RDS, OSS, ALB và IAM/RAM. Dùng **OOS** cho tác vụ vận hành như patching, health-check, điều phối start/stop dev instances, backup/restore thử nghiệm, xử lý OpsItem.

Một pipeline có thể:

```mermaid
flowchart LR
  Git["Git: IaC + OOS template"] --> CI["Lint / Review / Policy"]
  CI --> Plan["ROS/Terraform plan & review"]
  Plan --> Apply["Provision infrastructure"]
  Apply --> OOS["OOS post-deploy health check"]
  OOS --> Metrics["ARMS / CloudMonitor validation"]
  Metrics --> Release["Promote / rollback decision"]
```

Nếu OOS thay trực tiếp ECS security group hoặc RDS config vốn được Terraform/ROS quản lý, thay đổi đó có thể gây **configuration drift**. Quy định rõ **nguồn sự thật**, kiểm tra drift và quyết định có cập nhật IaC hay khôi phục cấu hình trước khi chạy lần áp dụng tiếp theo.

## 14. Giám sát executions, bảo mật và kiểm soát chi phí

### 14.1. Bằng chứng vận hành

Để tái dựng một lần chạy, lưu:

| Dữ liệu | Cần để làm gì |
| --- | --- |
| Template name + version | Biết chính xác logic nào đã chạy |
| Execution ID + timestamps | Liên hệ với sự kiện, alerts và API logs |
| Input params đã mask | Xác định region/target/owner nhưng tránh lộ secrets |
| Execution role | Biết OOS đã gọi API với quyền nào |
| Task outcomes + outputs | Xác định bước nào thành công/thất bại |
| Approval decision | Chứng minh thay đổi nhạy cảm được duyệt |
| ActionTrail và CloudMonitor/ARMS | Tương quan API mutations với tác động ứng dụng |
| Postchecks/rollback record | Chứng minh mục tiêu vận hành đã đạt |

**ActionTrail** cho thấy hoạt động API ở tầng cloud; **OOS execution details** cho thấy logic task; **ARMS/CloudMonitor** cho thấy hậu quả trên ứng dụng. Cần cả ba để kết luận runbook đã khắc phục sự cố.

### 14.2. Chi phí

Theo tài liệu tổng quan OOS hiện hành, **OOS không thu phí dịch vụ trực tiếp**. Tuy nhiên các tài nguyên được tạo hoặc sử dụng bởi template vẫn có thể phát sinh phí: ECS/RDS/SLB instance, snapshots, OSS storage/API, network traffic, logs và các dịch vụ quản lý khác. Lịch chạy quá thường xuyên có thể tăng API load, log volume và chi phí của tài nguyên liên quan.

Ví dụ, một runbook “backup trước khi patch” có thể tạo snapshot sau mỗi execution; nếu không có retention/cleanup, chi phí snapshot tăng liên tục. Một runbook stop/start ECS dev có thể tiết kiệm phí compute nhưng không bảo đảm dừng mọi khoản phí disk, snapshot và network.

### 14.3. Rate limits và quy mô

- Đặt concurrency thấp ở lần chạy đầu; tăng dần khi biết sức chịu tải API/target.
- Giới hạn target bằng resource group, tag, region, environment.
- Kiểm tra các service quotas và API throttling của ECS/RDS/OSS; có backoff hợp lý.
- Khi batch nhiều region, chuẩn hóa RegionId tại **mỗi task**, không để default tác động nhầm region.
- Kiểm tra child executions, template nested depth và kết quả từng item, không chỉ parent status.
- Tách read-only diagnostics khỏi disruptive remediation để quyền không vượt nhu cầu.

## 15. Xử lý lỗi phổ biến

| Hiện tượng | Nguyên nhân thường gặp | Kiểm tra và xử lý |
| --- | --- | --- |
| Template báo syntax/schema error | Sai thụt YAML, tên action/property, kiểu input | So với OOS action docs; kiểm tra `FormatVersion` và quoting tham số |
| `AccessDenied` khi execution chạy | OOS role thiếu quyền hoặc trust policy sai | Xem role thực tế, `GenerateExecutionPolicy`, RAM trust và resource scope |
| ECS `RunCommand` thất bại | Cloud Assistant agent không chạy, instance/region sai, quyền thiếu | Kiểm tra Cloud Assistant, guest OS, working dir, timeout và task output |
| API task thành công nhưng command chưa xong | `RunCommand` OpenAPI chỉ trả `InvokeId` | Dùng `WaitFor` + `DescribeInvocationResults` hoặc product action |
| Output rỗng | Region sai, filter quá hẹp, pagination, ValueSelector sai | Xem raw API response và task output trong execution |
| Schedule không chạy | EndDate đã qua, timezone/cron sai, role tạm hết hạn | Xem parent `Waiting`, child executions, `RamRole`, expression |
| Template con lỗi | Không tìm thấy TemplateName/version, param mismatch | Pin version, kiểm tra nested dependencies và max depth |
| Batch lỗi nhiều instance | Concurrency cao, targets sai, quota/API throttling | Giảm rate control, lọc theo tag, retry có kiểm soát |
| Runbook hoàn thành nhưng sự cố còn | Hậu kiểm chỉ xem API/instance status | Kiểm tra ARMS/CloudMonitor, health endpoint, DB dependency |
| Restart chạy lặp | Alarm chưa hồi phục hoặc nhiều event đồng thời | Cooldown/dedup, lock theo resource, escalation sang người duyệt |
| Khó audit | Template/version không được pin, thiếu execution mapping | Ghi execution ID, version, role, parameters đã che dữ liệu |
| Drift sau automation | OOS đã sửa tài nguyên Terraform/ROS quản lý | Reconcile với IaC state và quy trình change management |

## 16. Bài thực hành tổng hợp: chuẩn hóa quy trình kiểm tra ECS

### 16.1. Tình huống

Nhóm `order-service` có ba ECS **staging**, chạy trên một region Alibaba Cloud, thuộc resource group được phép thử. Mỗi lần release, nhóm cần biết máy nào đang Running, disk còn trống, ứng dụng đã lên và có lỗi 5xx hay không. Ban đầu làm thủ công, sau đó xây runbook OOS theo các mức:

- **Mức 1: read-only inventory** – dùng template `DescribeInstances` mục 5.
- **Mức 2: host diagnostics** – dùng `ACS::ECS::RunCommand` mục 6 cho một ECS.
- **Mức 3: batch** – chạy trên ba ECS với concurrency thấp.
- **Mức 4: scheduled** – kiểm kê định kỳ trong cửa sổ thử nghiệm, có `EndDate`.
- **Mức 5: human-approved remediation (thiết kế)** – đề xuất restart một ECS có lỗi, cần approval và hậu kiểm; không bắt buộc thực thi restart trong lab.

### 16.2. Công việc của học viên

1. Xác định tài khoản/region, resource group, tag `env=staging` và danh sách IDs thuộc quyền quản lý.
2. Tạo role chỉ đọc cho `DescribeInstances` hoặc sử dụng temporary permissions thích hợp; lưu bảng permission.
3. Tạo custom template từ mục 5, start execution với `status=Running`.
4. Đọc `Outputs.instanceIds`, ghi execution ID, thời gian, số instance và giải thích giới hạn pagination.
5. Tạo template chạy lệnh `uptime`/`df -h /` trên **một** ECS lab với Cloud Assistant, kiểm tra mã thoát và output.
6. Sửa thiết kế sang batch ba ECS có `RateControl.Concurrency=2` và `MaxErrors=0`; ghi kết quả từng máy.
7. Bổ sung `ACS::TimerTrigger` cho một job chỉ đọc, cấu hình `EndDate` UTC trong tương lai và quan sát parent/child executions.
8. Vẽ luồng OOS phản ứng khi ARMS/CloudMonitor cảnh báo API 5xx; chỉ rõ điểm cần approval, cooldown, rollback và hậu kiểm.
9. Mô tả cách lưu YAML trong Git, review template version và phân quyền để production không bị chạy nhầm.

### 16.3. Bằng chứng và tiêu chí đạt

| Hạng mục | Bằng chứng mong đợi |
| --- | --- |
| Hiểu OOS | Phân biệt chính xác template/task/action/execution |
| Template read-only | YAML lưu thành công, thực thi được và có output/region đúng |
| Permission | Chỉ ra ai tạo execution, role OOS assume và API permissions thực tế |
| Cloud Assistant | Output từ ECS lab, xác định rõ task chạy trong guest OS |
| Batch | Có rate control, đúng targets và nhìn được từng kết quả |
| Schedule | Trigger task đầu tiên, EndDate hợp lệ, hiểu parent/child executions |
| Remediation design | Có precheck, approval, hậu kiểm, rollback và chống chạy lặp |
| Auditing | Có execution ID, template version, input đã che dữ liệu, ActionTrail |
| IaC governance | Giải thích ảnh hưởng của OOS tới drift trong ROS/Terraform |
| Cost | Tách phí OOS khỏi phí dịch vụ được thao tác |

### 16.4. Câu hỏi tự kiểm tra

1. Vì sao một runbook OOS không giống một Terraform/ROS stack quản lý desired state?
2. `ACS::ExecuteAPI` và `ACS::ECS::RunCommand` khác nhau như thế nào về mức trừu tượng và kết quả?
3. Tại sao một execution có thể ở trạng thái `Waiting` dù không có lỗi?
4. Với `ACS::TimerTrigger`, vị trí trong `Tasks`, số trigger tối đa và `EndDate` có yêu cầu gì?
5. Khi dùng tài khoản RAM chạy template theo lịch, vì sao cần `RamRole` bền vững?
6. Nếu `DescribeInstances` trả ra 20 instance IDs, đó có chắc là toàn bộ tài khoản không?
7. Khi chạy `RunCommand` trực tiếp qua OpenAPI, vì sao phải chờ trạng thái invocation và kiểm tra exit code?
8. `OnError: ACS::NEXT` có rủi ro gì đối với bước backup hoặc authorization?
9. Tại sao cancel OOS execution không tự động rollback các API đã thực thi?
10. Nếu cùng alarm tạo ba execution restart cùng máy, cần thiết kế chống trùng thế nào?
11. Tại sao phải pin child template version trong production?
12. Nếu OOS đổi security group nhưng Terraform vẫn quản lý security group đó, sẽ xuất hiện vấn đề gì?
13. Khi OOS được cung cấp miễn phí, những khoản phí và giới hạn nào vẫn phải theo dõi?
14. Bằng chứng nào cho thấy runbook khôi phục được ứng dụng thay vì chỉ khởi động lại ECS thành công?

## 17. Tài liệu tham khảo chính thức Alibaba Cloud

Tài liệu sản phẩm, hành vi action, giới hạn, phiên bản và vị trí menu có thể thay đổi theo region/thời điểm. Kiểm tra các trang chính thức sau trước khi dùng template trên production:

1. [CloudOps Orchestration Service – What is OOS?](https://www.alibabacloud.com/help/en/oos/product-overview/introduction-to-oos) – mục đích, các kịch bản, billing.
2. [OOS – Terms](https://www.alibabacloud.com/help/en/oos/product-overview/terms) – template/task/action/execution.
3. [OOS – Template authoring guide](https://www.alibabacloud.com/help/en/oos/user-guide/template-coding-standard) – thứ tự field, naming, indentation và selectors.
4. [OOS – Template parameters](https://www.alibabacloud.com/help/en/oos/user-guide/overview-of-parameters-in-the-template) – input types và pseudo parameters.
5. [OOS – Common action properties](https://www.alibabacloud.com/help/en/oos/user-guide/common-action-attributes) – `OnError`, output, ví dụ `DescribeInstances`.
6. [OOS – Create a template](https://www.alibabacloud.com/help/en/oos/user-guide/create-a-template) – UI, custom template, batch commands.
7. [OOS – Process configuration editor](https://www.alibabacloud.com/help/en/oos/user-guide/use-the-oos-process-configuration-editor-to-create-a-template-two) – tạo template trực quan và chuyển YAML.
8. [OOS – RAM role](https://www.alibabacloud.com/help/en/oos/user-guide/ramrole) – quyền tạo execution và OOS assume role.
9. [OOS – GenerateExecutionPolicy API](https://www.alibabacloud.com/help/en/oos/developer-reference/api-oos-2019-06-01-generateexecutionpolicy) – sinh policy theo template.
10. [OOS – ACS::TimerTrigger](https://www.alibabacloud.com/help/en/oos/user-guide/acs-timertrigger) – lịch, ràng buộc, parent/child execution.
11. [OOS – ACS::Approve](https://www.alibabacloud.com/help/en/oos/user-guide/acs-approve) – chờ phê duyệt và webhook notification.
12. [OOS – ACS::Template](https://www.alibabacloud.com/help/en/oos/user-guide/acs-template) – template con và giới hạn nested depth.
13. [OOS – Cloud service actions](https://www.alibabacloud.com/help/en/oos/user-guide/cloud-product-action/) – danh sách action tích hợp.
14. [OOS – ACS-ECS-RunShellScript](https://www.alibabacloud.com/help/en/oos/user-guide/acs-ecs-runshellscript) – action RunCommand và outputs.
15. [OOS – ACS-ECS-BulkyRunCommand](https://www.alibabacloud.com/help/en/oos/user-guide/acs-ecs-bulkyruncommand) – chạy hàng loạt, rate control.
16. [OOS – Operation Center](https://www.alibabacloud.com/help/en/oos/user-guide/operation-and-maintenance-center/) – OpsItem và automated remediation.
17. [OOS – EventBridge default rules](https://www.alibabacloud.com/help/en/oos/user-guide/create-operations-items-by-using-default-rules) – tạo OpsItem theo sự kiện.
18. [OOS – StartExecution API](https://www.alibabacloud.com/help/en/oos/developer-reference/api-oos-2019-06-01-startexecution) – khởi chạy từ API/pipeline.
19. [OOS – Public templates](https://www.alibabacloud.com/help/en/oos/user-guide/public-templates/) – danh sách template chính thức để tham khảo.

**Kết quả quan trọng của bài:** runbook tốt không dừng ở việc gọi API tự động. Nó phải chọn **đúng tài nguyên**, dùng **đúng quyền**, thực thi theo **đúng điều kiện**, dừng an toàn khi lỗi và cung cấp **bằng chứng hậu kiểm**. OOS giúp biến những quy trình đó thành Operations as Code có thể quản trị, tái sử dụng và truy vết.

