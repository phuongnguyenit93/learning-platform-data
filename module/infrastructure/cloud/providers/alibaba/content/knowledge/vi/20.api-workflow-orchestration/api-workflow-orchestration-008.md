# CloudFlow và điều phối tác vụ nhiều bước trên Alibaba Cloud

Một khách hàng đặt hàng trên ứng dụng Spring Boot. Hệ thống phải kiểm tra đơn, giữ tồn kho, ghi nhận thanh toán, tạo vận đơn và gửi thông báo. Các bước này có thể chạy trên **Function Compute (FC)**, ECS/ACK, RDS, ApsaraMQ và API của đối tác. Một request HTTP kéo dài trong khi chờ tất cả các hệ thống hoàn tất sẽ dễ gặp timeout, trong khi cách viết chuỗi callbacks và bảng trạng thái thủ công rất khó kiểm toán và phục hồi khi có sự cố.

**Alibaba Cloud CloudFlow (còn được gọi là Serverless Workflow trong một số tài liệu/API)** là dịch vụ điều phối tác vụ phân tán được quản lý. Thay vì một hàm duy nhất tự gọi nhiều dịch vụ và quản lý toàn bộ retry, ta định nghĩa một **state machine** gồm các bước, nhánh điều kiện, thực thi song song, chờ, xử lý lỗi và kết thúc. CloudFlow theo dõi tiến độ thực thi và nối tiếp các bước theo workflow definition; logic nghiệp vụ và tác động lên database vẫn do ứng dụng hoặc dịch vụ đích chịu trách nhiệm.

Bài thuộc chương **API và điều phối ứng dụng** của mô-đun **CLOUD_PROVIDERS_ALIBABA**, kết nối kiến thức về ECS, ACK, FC, RDS, RAM, VPC, EventBridge, OSS, API Gateway, quan sát hệ thống và chi phí. Trọng tâm là **thiết kế luồng nhiều bước an toàn, có thể khôi phục, đo lường và kiểm soát side effects**, không chỉ kéo thả các ô trong giao diện.

> **Phạm vi tại 11/2026:** Ưu tiên **CloudFlow phiên bản mới** và YAML FDL dạng **Type: StateMachine / SpecVersion: v1 / StartAt / States**. Một số bài cũ vẫn dùng FDL lowercase **version: v1 / type: flow / steps**; không trộn cú pháp hai đời trong một flow. Ví dụ dùng **ap-southeast-1 (Singapore)** để minh họa, nhưng phải xác nhận trạng thái hỗ trợ của CloudFlow/FC/EventBridge và từng tích hợp trong tài khoản/region trước khi tạo. Tên ARN, role, workflow, payload, thời lượng và phí ví dụ không phải tài nguyên hay SLA thực tế.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **orchestration** với **choreography**, API request chain, event routing và database transaction.
2. Chọn **Standard mode** hay **Express mode** theo thời gian chạy, callback, latency, throughput và quan sát thực thi.
3. Đọc/viết **FDL StateMachine** với **Task, Pass, Choice, Parallel, Map, Wait, Succeed, Fail**, StartAt/Next/End.
4. Thiết kế **input/output propagation**, JSONPath, InputConstructor/OutputConstructor, giữ payload nhỏ và giảm rủi ro rò rỉ PII.
5. Kết nối **FC:InvokeFunction**, Alibaba Cloud OpenAPI, HTTP:Request, EventBridge:PutEvents và các service integration modes phù hợp.
6. Sử dụng **Retry, Catch, timeout**, phân biệt transient errors, permanent errors và tác động của retry sau khi service đích đã commit.
7. Thiết kế **Saga compensation**, idempotency, business state guard và transactional outbox cho quy trình thanh toán–giữ hàng.
8. Gọi **StartExecution/StartSyncExecution**, theo dõi **DescribeExecution/GetExecutionHistory**, thiết kế API status polling và event-driven schedules.
9. Cấu hình **RAM execution role, FC invocation permission, TLS/secret management, VPC/private endpoints** theo nguyên tắc least privilege.
10. Đo **số lần chuyển trạng thái, tỉ lệ lỗi, độ trễ, Map fan-out, downstream quotas, cost**, xây runbook và bài lab fault injection.

## 2. Khi nào cần workflow orchestration?

### 2.1 Ba kiểu tổ chức luồng

| Kiểu | Ý tưởng | Ưu điểm | Điểm yếu |
| --- | --- | --- | --- |
| **Synchronous call chain** | HTTP API gọi Service A → B → C | Đơn giản khi 2–3 thao tác ngắn | Request timeout, retry không rõ, khó phục hồi |
| **Event choreography** | A phát event, B/C phản ứng qua MQ/EventBridge | Loosely coupled, mở rộng từng dịch vụ | Khó thấy end-to-end state, dependency và compensation phân tán |
| **Central orchestration (CloudFlow)** | State machine nắm bước kế tiếp, retry/catch và history | Trực quan luồng, kiểm toán, tích hợp callbacks và automation | Tăng phụ thuộc orchestrator, step transitions/cost, phải thiết kế idempotency |

**Không nhất thiết chọn một trong ba cho toàn hệ thống.** Ứng dụng có thể dùng CloudFlow điều phối **các bước nghiệp vụ quan trọng**, EventBridge fan-out **notifications không chặn quy trình**, ApsaraMQ xử lý **events cần streaming**, còn RDS giữ **transactional source of truth**.

### 2.2 Những trường hợp CloudFlow phù hợp

- **Order fulfillment:** validate → reserve inventory → payment check → shipping → notify, có rollback/compensation nếu một bước lỗi.
- **Media pipeline:** OSS upload → validate → tạo thumbnail → chạy OCR hoặc AI → ghi metadata → publish.
- **Data pipeline nhỏ:** EventBridge schedule → gọi FC trích xuất dữ liệu → transform → export OSS → gửi kết quả.
- **Human approval:** chờ reviewer phê duyệt đơn có giá trị cao qua **custom callback**.
- **Cloud resource automation:** kiểm tra ECS instance, gọi OpenAPI/FC theo policy, chờ tác vụ bất đồng bộ.
- **Batch fan-out:** Map xử lý danh sách object keys qua FC, với concurrency limit và fault tolerance rõ.

**Không nên dùng CloudFlow thay** các hệ thống xử lý streaming rất cao, RDS ACID, MQ bảo đảm per-key ordering hoặc một batch compute engine như Spark; CloudFlow tổ chức **khi nào** gọi và **phản ứng ra sao**, không thay engine tính toán dữ liệu lớn.

## 3. Kiến trúc CloudFlow trong hệ sinh thái Alibaba Cloud

~~~mermaid
flowchart TB
  CLIENT["Mobile/Web client"] --> GW["API Gateway / ALB / Spring Boot API"]
  OSS["OSS ObjectCreated"] --> EBR["EventBridge event rule"]
  TIMER["Scheduled trigger"] --> EBR
  EBR --> START["CloudFlow StartExecution"]
  GW --> START
  subgraph CLOUD["CloudFlow: persisted workflow state"]
    START --> VALID["Task: Validate order"]
    VALID --> CHOOSE{"Choice: available?"}
    CHOOSE -->|Yes| RES["Task: Reserve inventory"]
    RES --> PAY["Task: Charge or verify payment"]
    PAY --> SHIP["Task: Create shipment"]
    SHIP --> DONE["Succeed"]
    CHOOSE -->|No| FAIL["Fail or business rejection"]
  end
  VALID -. "Invoke" .-> FC["Function Compute"]
  RES -. "Invoke" .-> FC
  PAY -. "Invoke" .-> FC
  SHIP -. "Invoke" .-> FC
  FC --> DB["RDS: business state + dedup"]
  FC --> MQ["EventBridge / ApsaraMQ"]
  CLOUD --> OBS["Execution history / ActionTrail / SLS"]
~~~

**Từng lần chạy** là một **Execution** có input, trạng thái, output/error và chuỗi state transitions riêng. **Workflow definition** là bản thiết kế tái sử dụng; một khách hàng đặt hàng mới tạo Execution mới chứ không yêu cầu viết flow mới.

### 3.1 Các thành phần và ranh giới trách nhiệm

| Thành phần | CloudFlow xử lý | Ứng dụng/đội vận hành vẫn phải xử lý |
| --- | --- | --- |
| Definition/state machine | Bước, chuyển trạng thái, phân nhánh, persist trạng thái theo mode | Business rules và correctness |
| Task integration | Gọi FC/OpenAPI/HTTP theo cấu hình | Endpoint thực sự tồn tại, permissions, input/output contract |
| Retry/Catch | Thử lại hoặc rẽ nhánh khi lỗi | Side-effect idempotency và compensation |
| Wait/callback | Giữ execution chờ theo giới hạn mode | Xác thực người phản hồi, timeout, token security |
| Map/Parallel | Tạo nhánh và hợp nhất kết quả | Downstream capacity, non-conflicting writes, rate limiting |
| Logs/history | Cung cấp execution/step events | Audit retention, traces, PII minimization, alerts |
| Billing | Tính theo step transitions theo chính sách sản phẩm | FC/RDS/OSS/EventBridge/API Gateway phí riêng |

**CloudFlow không tạo distributed ACID transaction** giữa thanh toán, RDS và API đối tác. Nếu một bước đã charge tiền rồi bước kế tiếp lỗi, CloudFlow có thể gọi compensation, nhưng không thể tự đảm bảo refund đã hoàn tất nếu downstream không hỗ trợ idempotency và business reconciliation.

## 4. CloudFlow Standard và Express: chọn trước khi triển khai

Theo [Standard and express modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/standard-workflow-and-express-workflow) cập nhật 03/2026:

| Tiêu chí | **Standard mode** | **Express mode** |
| --- | --- | --- |
| Mục tiêu | Orchestration lâu, có checkpoint/history đầy đủ | API orchestration nhanh, throughput lớn |
| Thời gian tối đa công bố | **1 năm** | **5 phút** |
| Execution model | Bất đồng bộ, lưu tiến độ từng bước | Đồng bộ, trả kết quả khi hoàn tất |
| Delivery semantics | **At-least-once**; state có thể chạy lại | Retry system errors, cần policy application riêng |
| Start rate tham khảo | **100 QPS** | **1.000 QPS** mặc định, có thể xin tăng |
| Concurrency tham khảo | **10.000** | **10.000** mặc định, có thể xin tăng |
| TaskMode | RequestComplete, WaitForCustomCallback, WaitForSystemCallback | **Chỉ RequestComplete** |
| Lịch sử thực thi | Persisted full execution history, API query | Khác Standard; kiểm tra công cụ/edition hiện tại |
| Use case | Order approval, long-running jobs, Saga, human steps | Request validation/short microservices API |

Các mức trên là **giới hạn được tài liệu công bố**, không phải throughput đã đạt được trong account của bạn. Quotas có thể phụ thuộc account/region và thay đổi qua support ticket. Khả năng gọi đồng thời của FC, RDS connections và HTTP API thường thấp hơn khả năng tạo Executions.

### 4.1 Cây chọn mode

~~~mermaid
flowchart TD
  A["Thời gian toàn workflow có thể trên 5 phút?"] -->|Có| STD["Standard"]
  A -->|Không| B{"Cần external/human callback hay durable history dài?"}
  B -->|Có| STD
  B -->|Không| C{"API latency-sensitive và QPS lớn?"}
  C -->|Có| EXP["Express (RequestComplete only)"]
  C -->|Không| D["Standard hoặc Express: benchmark và cân nhắc ops/cost"]
~~~

**Đừng dùng Express để chờ approval 30 phút** hoặc WaitForCustomCallback. Ngược lại không tự mặc định Standard phù hợp cho endpoint trả HTTP response vài chục mili-giây với hàng nghìn QPS nếu Express có thể giảm chi phí và độ trễ trong giới hạn SLO.

### 4.2 Ràng buộc của Wait state

Theo [Wait state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/wait-wait) trong FDL mới, mỗi bước **Wait** hỗ trợ khoảng **1–300 giây** ở Standard và **1–20 giây** ở Express. Đây là giới hạn **mỗi Wait state**, khác với **maximum duration của toàn Execution**. Để chờ người duyệt hàng giờ/ngày, hãy dùng Standard với **WaitForCustomCallback** hoặc cơ chế scheduling/callback đúng thiết kế, không ghép hàng nghìn bước Wait để polling gây chi phí.

## 5. FDL phiên bản mới và cú pháp dễ nhầm

CloudFlow phiên bản mới dùng **Flow Definition Language (FDL)** dạng state machine. Định nghĩa phổ biến:

~~~yaml
Type: StateMachine
Name: hello-cloudflow-lab
SpecVersion: v1
StartAt: SayHello
States:
  - Type: Pass
    Name: SayHello
    Next: Complete
  - Type: Succeed
    Name: Complete
~~~

Các tên trường **phân biệt chữ hoa/chữ thường**, nên **Type** khác **type**. **StartAt** trỏ tới tên state đầu tiên; **Next** trỏ sang một state trong cùng scope; **End: true** đánh dấu state kết thúc scope, còn **Succeed** kết thúc thành công sớm. Sơ đồ FDL hoàn chỉnh có thể có **Pass**, **Task**, **Choice**, **Parallel**, **Map**, **Wait**, **Succeed**, **Fail**.

### 5.1 So cú pháp cũ và mới

| Ý nghĩa | FDL đời cũ | FDL mới (ưu tiên) |
| --- | --- | --- |
| Root | **type: flow** | **Type: StateMachine** |
| Version | **version: v1/v1beta1** | **SpecVersion: v1** |
| Các bước | **steps** | **States + StartAt** |
| Điều hướng | **goto** | **Next** |
| Vòng lặp | **foreach** | **Map** |
| Input/output | **inputMappings/outputMappings** | **InputConstructor/OutputConstructor** |
| Retry interval scaling | **multiplier** | **BackoffRate** |
| Error payload | **error/cause** | **Code/Detail** |

**Không chép ví dụ lowercase từ bài FDL/Serverless Workflow đời cũ rồi thêm States/Next mới vào cùng definition.** Alibaba Cloud có hướng dẫn **conversion tool**, song phải xem lại placeholder và xác minh behavior trong **Workflow Studio** trước khi áp dụng production. [Differences and compatibility between versions](https://www.alibabacloud.com/help/en/serverless-workflow/latest/differences-and-compatibility-between-old-and-new-versions-of-serverless).

### 5.2 Quy ước authoring

- Một state có **Name** dễ nhận diện, ví dụ ReserveInventory, CapturePayment, SendReceipt.
- Dùng **StartAt + Next** nhất quán, không tạo state không thể đi tới hoặc vòng lặp vô tận.
- Mỗi Task có **contract**: input schema, output schema, success status, errors, timeout và idempotency key.
- Không dùng input/output payload lớn để mang ảnh/video/blob; truyền **OSS URI** và metadata cần thiết.
- Đặt **workflow definition version, release tag và change ticket** trong repository được duyệt, pin FC alias/version.
- Phân biệt **service API accepted** với **business operation completed**; TaskMode phải khớp.

## 6. Bộ state cơ bản: Pass, Choice, Wait, Succeed và Fail

### 6.1 Pass không gọi tài nguyên bên ngoài

**Pass** dùng để tạo placeholder, truyền hoặc biến đổi dữ liệu, và thử luồng trước khi có FC thật. Khi thiếu InputConstructor/OutputConstructor, Pass thường chuyển tiếp input theo semantics của FDL mới. Đây là state phù hợp để thử StartAt/Next/Choice và quan sát Execution history mà không tạo ảnh hưởng tới RDS.

~~~yaml
Type: StateMachine
Name: pass-two-steps-lab
SpecVersion: v1
StartAt: NormalizeInput
States:
  - Type: Pass
    Name: NormalizeInput
    Next: MarkSuccess
  - Type: Pass
    Name: MarkSuccess
    End: true
~~~

Gửi input:

~~~json
{"orderId":"order-demo-1001","amount":150000,"currency":"VND"}
~~~

**Kỳ vọng:** flow kết thúc thành công, không gọi FC hoặc API khác, và execution history cho thấy hai state Pass. Pass giúp kiểm tra điều hướng, **không thực thi validate SQL/JSON schema** thay cho ứng dụng.

### 6.2 Choice: chọn đúng một nhánh theo điều kiện

**Choice** đánh giá các **Branches** theo thứ tự định nghĩa và chọn **nhánh đầu tiên khớp**. **Default bắt buộc** trong FDL mới; Choice **không có Next/End tại chính state**. Mỗi Branch có Condition và Next riêng. [Choice state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/select-choice).

~~~yaml
Type: StateMachine
Name: order-routing-lab
SpecVersion: v1
StartAt: CheckOrderStatus
States:
  - Type: Choice
    Name: CheckOrderStatus
    Branches:
      - Condition: $Input.status == "APPROVED"
        Next: ProcessApproved
      - Condition: $Input.status == "REJECTED"
        Next: ProcessRejected
    Default: UnknownStatus

  - Type: Pass
    Name: ProcessApproved
    End: true

  - Type: Pass
    Name: ProcessRejected
    End: true

  - Type: Fail
    Name: UnknownStatus
    Code: InvalidOrderStatus
    Detail: status was not APPROVED or REJECTED
~~~

Chạy ba inputs:

~~~json
{"orderId":"o-1001","status":"APPROVED"}
{"orderId":"o-1002","status":"REJECTED"}
{"orderId":"o-1003","status":"UNKNOWN"}
~~~

Hai case đầu thành công qua Pass tương ứng; case thứ ba đi tới Fail. **Unknown input phải có nhánh xử lý rõ**, không để trạng thái chưa được định nghĩa dẫn tới “workflow xanh nhưng nghiệp vụ không làm gì”. Trong hệ thật, có thể đưa invalid input tới Task gửi audit rồi Fail.

### 6.3 Wait: hoãn chuyển state có kiểm soát

~~~yaml
Type: StateMachine
Name: wait-and-continue-lab
SpecVersion: v1
StartAt: WaitBriefly
States:
  - Type: Wait
    Name: WaitBriefly
    Seconds: 5
    Next: Continue
  - Type: Succeed
    Name: Continue
~~~

**Wait** thích hợp delay nhỏ giữa hai API calls, không tự giải quyết external callback, long-polling hoặc durable queue. Khi cần chờ partner xử lý xong, chọn **WaitForCustomCallback** hoặc **WaitForSystemCallback** ở Standard.

### 6.4 Succeed/Fail khác lỗi Task

| State | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Succeed** | Chủ động kết thúc thành công | Đơn hàng từ chối hợp lệ mà nghiệp vụ đã phản hồi xong |
| **Fail** | Chủ động kết thúc thất bại với Code/Detail | Input thiếu field bắt buộc; invariant không đúng |
| **Task failure** | API/function/timeout thất bại | FC timeout, RDS deadlock, 429 |
| **Choice default** | Điều hướng khi không branch nào khớp | Reject unknown status hoặc default pathway |

Từ chối nghiệp vụ hợp lệ **không nhất thiết phải là Execution Failed**; một luồng có thể Succeed với output status=REJECTED. Quy ước success/failure phải nhất quán giữa orchestration, API response và metric nghiệp vụ.

## 7. Parallel: chạy các nhánh độc lập và đồng bộ kết quả

**Parallel** cho phép nhiều branches chạy **đồng thời**, mỗi branch có StartAt/States riêng. State Parallel chỉ hoàn thành sau khi các branches hoàn thành theo semantics, rồi tổng hợp kết quả; các nhánh không bảo đảm thứ tự hoàn tất. Theo FDL mới 03/2026, tối đa **50 branches** cho một Parallel state. Tài liệu FDL cũ mô tả 100, **không dùng giới hạn cũ cho definition mới**. [Parallel state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/parallel).

### 7.1 Ví dụ hai bước kiểm tra độc lập

~~~yaml
Type: StateMachine
Name: parallel-checks-lab
SpecVersion: v1
StartAt: RunChecks
States:
  - Type: Parallel
    Name: RunChecks
    Next: Complete
    Branches:
      - StartAt: CheckInventory
        States:
          - Type: Pass
            Name: CheckInventory
            OutputConstructor:
              inventoryAvailable: true
            End: true
      - StartAt: CheckCustomer
        States:
          - Type: Pass
            Name: CheckCustomer
            OutputConstructor:
              customerEligible: true
            End: true

  - Type: Succeed
    Name: Complete
~~~

Output các nhánh có dạng một object gom theo **Branch0**, **Branch1** theo mặc định của FDL mới, ví dụ:

~~~json
{
  "Branch0": {"inventoryAvailable": true},
  "Branch1": {"customerEligible": true}
}
~~~

**Không assume Parallel output là một array giống FDL cũ.** Khi ghép nhánh vào các state tiếp theo, thiết kế **OutputConstructor** để tạo schema ổn định, tránh downstream phụ thuộc “Branch0 là tồn kho” nếu người khác đổi thứ tự nhánh.

### 7.2 Khi nào hai việc thật sự độc lập?

Đọc inventory availability và customer credit score **có thể chạy song song** nếu cùng dựa trên một snapshot/điều kiện được phép. Nhưng **charge payment** và **reserve inventory** nếu chạy song song có thể cùng thành công/lỗi trong thứ tự bất kỳ, dẫn tới phải compensate cả hai; đôi khi đơn giản hơn khi reserve trước rồi charge.

~~~text
Safe parallel candidates:
  - Fetch product metadata
  - Fetch customer eligibility
  - Fetch shipping fee options

Risky if parallel without explicit Saga:
  - Capture real payment
  - Deduct physical stock
  - Issue non-cancellable external shipment
~~~

Nếu một branch thất bại, **đừng tự tin tất cả side effects nhánh khác đã được rollback**. Một FC/HTTP call bên ngoài có thể đã commit trước khi CloudFlow báo lỗi; phải đối chiếu và thực hiện compensation.

## 8. Map: lặp qua danh sách, kiểm soát fan-out

**Map** áp dụng cùng một đoạn workflow cho nhiều items. Phân biệt:

- **Inline Map:** duyệt items từ input trong giới hạn của Map/FDL, concurrency do mode thực tế hỗ trợ.
- **Distributed Map:** từng item/batch là **sub-workflow execution** riêng, có **Processor/ProcessorConfig**, hỗ trợ ItemReader từ OSS, ResultWriter và fault-tolerance policies.
- **Parallel:** số nhánh được định nghĩa tĩnh và các branches thường xử lý tác vụ khác nhau.

### 8.1 Ví dụ Distributed Map chỉ dùng Pass

~~~yaml
Type: StateMachine
Name: map-batches-lab
SpecVersion: v1
StartAt: ProcessItems
States:
  - Type: Map
    Name: ProcessItems
    ProcessorConfig:
      ExecutionMode: Express
    ItemsPath: $Input.Items
    MaxConcurrency: 3
    Processor:
      StartAt: EchoItem
      States:
        - Type: Pass
          Name: EchoItem
          End: true
    End: true
~~~

Input:

~~~json
{
  "Items": [
    {"objectKey": "bronze/a.json"},
    {"objectKey": "bronze/b.json"},
    {"objectKey": "bronze/c.json"},
    {"objectKey": "bronze/d.json"}
  ]
}
~~~

Theo [Distributed Map mode](https://www.alibabacloud.com/help/en/serverless-workflow/latest/distributed-mode), MaxConcurrency giới hạn số sub-workflow executions đang chạy; **không bảo đảm item A hoàn tất trước item B**. Nếu file b.json lỗi, cần chính sách **retry per item, tolerated failures và reconciliation**.

### 8.2 Dùng OSS khi input lớn

Đừng đưa toàn bộ danh sách 100.000 object keys hoặc ảnh vào workflow JSON input. Với Distributed Map, **ItemReader** có thể đọc dữ liệu từ OSS theo định dạng được hỗ trợ, ví dụ **OSS_CSV, OSS_JSON_LIST, OSS_OBJECTS, OSS_INVENTORY_FILES**; **ResultWriter** lưu kết quả về OSS. Phải xác minh RAM OSS read/write permissions, bucket region, object size, schema, item quotas và storage costs.

### 8.3 Tolerated failures: thành công không bằng toàn bộ items đã thành công

Với Map processing 10.000 objects, **ToleratedFailureCount=100** có nghĩa Map có thể cho phép một lượng sub-executions thất bại theo policy. Điều đó **không phù hợp nếu 10.000/10.000 hóa đơn đều phải xử lý**. Với thumbnails có thể regenerate, tolerated failures đôi khi hợp lý; phải lưu danh sách failed object keys và chạy reconciliation.

**Không lấy output trạng thái SUCCEEDED của Map làm bằng chứng tất cả items đã thành công** nếu đã đặt threshold cho phép lỗi. Tạo data-quality check như successful_count + failed_count = total_count, với business deadline rõ.

## 9. Truyền dữ liệu giữa states và payload boundary

### 9.1 Input, output, context

- **Execution input:** JSON mà StartExecution nhận, ví dụ orderId và requestId.
- **State input:** dữ liệu state đang nhận từ parent/previous state; tham chiếu qua **$Input** trong FDL mới.
- **Task result:** response của FC/OpenAPI/HTTP, có thể khác shape so với API input.
- **OutputConstructor:** biến đổi response/result thành output phù hợp state tiếp theo.
- **Workflow context:** thông tin execution/state và biến ngữ cảnh, có thể tham chiếu qua **$Context** theo FDL hỗ trợ.

FDL cũ có **$input, $local, inputMappings/outputMappings** với semantics riêng; không áp thẳng cách trộn local variables của FDL cũ cho **$Input/$Context** của StateMachine mới.

### 9.2 Ví dụ mạch dữ liệu ứng dụng

~~~text
StartExecution input:
  orderId, requestId, amount
     |
     v
ValidateOrder:
  body: {orderId, requestId, amount}
  output: {validated:true, total:150000, currency:"VND"}
     |
     v
ReserveInventory:
  input requires: orderId, total, currency
  output: {reservationId, reserved:true}
     |
     v
CapturePayment:
  input requires: orderId, reservationId, amount, idempotencyKey
  output: {paymentId, status:"CAPTURED"}
     |
     v
Persist business result (RDS) and notify
~~~

Nếu Task A trả nguyên API response rất lớn với metadata, response mapping của state kế tiếp có thể sai hoặc **vượt kích thước data payload**.

### 9.3 Không truyền bytes dữ liệu lớn trong workflow

Một số tài liệu **FDL đời cũ** công bố giới hạn input/output/local variables **32 KiB** mỗi step; **quota cho FDL mới phải tra theo đúng phiên bản** vì không thể suy giới hạn cũ giống mọi state mode. Dù quota thế nào, kiến trúc an toàn là:

~~~json
{
  "requestId": "req-1001",
  "object": {
    "bucket": "orders-lab-bucket",
    "key": "jobs/req-1001/input.json",
    "versionId": "optional-object-version"
  },
  "traceId": "trace-demo-001"
}
~~~

Không đặt ảnh nhị phân, danh sách records chứa PII hoặc AccessKey vào Execution input/output. Lưu payload bền trên **OSS với SSE/KMS, access policy, TTL và object version**; truyền **URI + checksum/version** để tránh bước tiếp theo đọc nhầm object đã bị ghi đè.

### 9.4 Input validation phải nằm ở ranh giới tin cậy

CloudFlow Choice kiểm tra một biểu thức, **không thay JSON Schema validation, authentication hoặc authorization**. Trước khi mở thực thi có thể xác minh payload ở Spring Boot/API Gateway, sau đó FC ValidateOrder còn phải kiểm tra **source of truth**, order ownership, amount/currency và business transition. Đừng tin status=APPROVED do client tự gửi để gọi capture payment.

## 10. Task integration: FC, Alibaba Cloud API và HTTP

**Task** là state thực hiện một thao tác ngoài CloudFlow. Trong FDL mới, Task có **Action** định danh dịch vụ/API operation:

| Action | Làm gì? | Khi sử dụng |
| --- | --- | --- |
| **FC:InvokeFunction** | Gọi Function Compute function | Validate order, transform metadata, DB transaction wrapper |
| **ECS:DescribeInstances** | Gọi Alibaba Cloud OpenAPI | Kiểm tra trạng thái ECS trước maintenance |
| **EventBridge:PutEvents** | Publish event vào EventBridge bus | Thông báo các downstream systems độc lập |
| **HTTP:Request** | Gọi HTTP/HTTPS endpoint ngoài | API đối tác được bảo vệ bởi auth/TLS |
| **CloudFlow/child workflow action** | Gọi workflow phụ qua service integration nếu hỗ trợ | Tách sub-workflows tái sử dụng |

CloudFlow tích hợp nhiều Alibaba Cloud APIs trực tiếp theo FDL mới. Tuy nhiên **mỗi API có request fields, permissions, limits và asynchronous semantics khác nhau**; người dùng phải đọc đúng tài liệu target operation, không nghĩ Action nào cũng nhận tham số tùy ý. [Task state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/task-task).

### 10.1 Ví dụ gọi FC

~~~yaml
Type: StateMachine
Name: fc-validation-lab
SpecVersion: v1
StartAt: ValidateOrder
States:
  - Type: Task
    Name: ValidateOrder
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      invocationType: Sync
      resourceArn: acs:fc:ap-southeast-1:ACCOUNT_ID:functions/validate-order/LATEST
      body:
        orderId: order-demo-1001
        requestId: req-demo-0001
    Timeout: "20"
    Next: Complete

  - Type: Succeed
    Name: Complete
~~~

Đây là **mẫu FDL với ARN/account ID placeholder**. Trước khi chạy, người học phải tạo FC function phù hợp, cấu hình role, thay ARN và **chuyển static body thành dynamic mapping từ Execution input** theo nhu cầu. **LATEST** tiện cho lab nhưng production nên dùng alias/version kiểm soát để execution dài không vô tình trộn behavior của nhiều deployment.

### 10.2 FC TaskMode không đồng nghĩa FC invocationType

**TaskMode** quyết định khi nào **CloudFlow** coi state hoàn tất. **invocationType** là cách gọi **Function Compute** (Sync/Async) theo API. Chúng liên quan nhưng không đồng nhất:

| TaskMode | FC/API behavior | Khi CloudFlow chuyển tiếp | Mode hỗ trợ |
| --- | --- | --- | --- |
| **RequestComplete** | Gửi request và nhận response | Sau API response | Standard, Express |
| **WaitForSystemCallback** | Khởi chạy job async mà service tích hợp báo kết thúc | Sau completion callback của service | Standard |
| **WaitForCustomCallback** | Gửi task token cho external worker/human action | Sau khi gọi ReportTaskSucceeded/ReportTaskFailed | Standard |

**Ngộ nhận quan trọng:** RequestComplete với **invocationType: Async** có thể chỉ biết **FC request đã được chấp nhận**, không có nghĩa business job đã xong. Nếu workflow phải đợi video transcoding 20 phút hoặc chờ thanh toán đối soát xong, phải chọn đúng callback integration mode (nếu dịch vụ hỗ trợ) hoặc thiết kế Task khác, không nối ngay CreateInvoice sau Async acceptance.

### 10.3 Ví dụ gọi Cloud OpenAPI

~~~yaml
Type: StateMachine
Name: ecs-readonly-check-lab
SpecVersion: v1
StartAt: InspectECS
States:
  - Type: Task
    Name: InspectECS
    Action: ECS:DescribeInstances
    TaskMode: RequestComplete
    Parameters:
      RegionId: ap-southeast-1
      VpcId: vpc-placeholder
    End: true
~~~

Đoạn này **chỉ mang tính đọc metadata** nhưng vẫn cần **RAM role có quyền ecs:DescribeInstances theo policy hợp lệ và resource scope phù hợp**. Đây là quyền quản lý Alibaba Cloud ECS, không phải database user permission. Thay placeholder và kiểm tra field support trước khi gọi.

### 10.4 HTTP third-party integration

**HTTP:Request** cho phép CloudFlow gọi endpoint HTTPS. Thiết kế:

- Chỉ gọi domain được phê duyệt; bảo vệ khỏi **SSRF** nếu URL được xây từ input người dùng.
- Bật TLS certificate validation, không chuyển API key trong query string.
- Secret storage/rotation cho outbound auth, tránh lưu Bearer token trong workflow definition hoặc execution logs.
- Phân biệt HTTP 200 trả **business error** trong body với một API Task thành công theo transport.
- Rate-limit, timeout, retry có idempotency, circuit breaker/bulkhead ở service đích.
- Xem giới hạn proxy, private connectivity và cách CloudFlow workers truy cập VPC endpoints của integration thực tế.

Một HTTP call thành công **không tự xác nhận đối tác đã commit side effect** nếu họ trả accepted/queued; cần callback/status API hoặc reconciliation.

## 11. Ba chế độ tích hợp: RequestComplete và callbacks

### 11.1 RequestComplete

~~~mermaid
sequenceDiagram
    participant F as CloudFlow
    participant FC as Function Compute
    participant DB as RDS
    F->>FC: InvokeFunction(Sync)
    FC->>DB: Validate/write transaction
    DB-->>FC: Commit result
    FC-->>F: Result
    Note over F: Advance only after API response
~~~

Phù hợp khi thao tác ngắn và downstream có thể trả **kết quả thực**. Trong Express mode chỉ có RequestComplete; nếu endpoint cần chờ lâu hơn 5 phút, Express không phù hợp.

### 11.2 WaitForSystemCallback

~~~text
CloudFlow Task:
  Submit async operation to supported integrated service
    → Target service accepts operation
    → CloudFlow waits
    → Target service reports actual completion
    → CloudFlow advances
~~~

**Không phải mọi Alibaba API hỗ trợ system callback.** Chỉ dùng khi tài liệu service integration xác nhận hỗ trợ; đừng đổi TaskMode thành WaitForSystemCallback cho HTTP:Request bất kỳ rồi kỳ vọng CloudFlow tự quan sát background job.

### 11.3 WaitForCustomCallback

~~~mermaid
sequenceDiagram
    participant CF as CloudFlow Standard
    participant FC as Function Compute
    participant HUM as Approval UI/partner
    participant API as CloudFlow Callback API
    CF->>FC: Invoke with short-lived task token
    FC->>HUM: Create approval request (store token securely)
    FC-->>CF: Request accepted
    Note over CF: Task remains waiting
    HUM->>API: Approved/rejected via trusted backend
    API->>CF: ReportTaskSucceeded/ReportTaskFailed
    CF->>CF: Continue workflow with callback result
~~~

Với TaskMode **WaitForCustomCallback**, CloudFlow tạo task token và tạm dừng state đến khi external worker gọi **ReportTaskSucceeded** hoặc **ReportTaskFailed** (hay timeout). Token không phải URL công khai để ai có được cũng approve; cần **authenticate/authorize** reviewer ở backend rồi mới dùng token. [Service integration modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/service-integration-pattern).

### 11.4 Security checklist cho callback

1. Lưu **execution ID, task token, requestId, reviewer identity và expiration** trong backend được bảo vệ.
2. Mỗi token chỉ gắn một **approval step cụ thể**, không phát qua email/webhook công khai dưới dạng raw token.
3. Dùng **idempotent decision** và unique approval record; hai lần click Approve không được charge tiền hai lần.
4. Validate **role của reviewer, trạng thái business hiện tại và deadline** trước khi ReportTaskSucceeded.
5. Nếu webhook/approval đến sau timeout, xử lý **late callback** như conflict, không tự mở lại một execution đã failed.
6. EventBridge nhận approval event **không tự có quyền ReportTaskSucceeded** nếu chưa cấp RAM thích hợp.

### 11.5 Huỷ workflow không chắc huỷ underlying job

Khi **WaitForSystemCallback** bị dừng, CloudFlow có thể **best-effort cancel** job tích hợp, nhưng cancellation có thể thất bại do quyền hoặc service outage. Task trên FC/EMR/HTTP external có thể **tiếp tục chạy và phát sinh phí hoặc side effect**. Phải có runbook kiểm tra trạng thái downstream, timeout/idempotency và cleanup độc lập. [System callback cancellation behavior](https://www.alibabacloud.com/help/en/serverless-workflow/latest/service-integration-pattern).

## 12. Retry, Catch và Timeout: xử lý có phân loại

Theo [CloudFlow error handling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/error-handling), các state **Task, Parallel, Map** hỗ trợ **Retry/Catch**. **Retry được đánh giá trước**, chỉ khi hết retry attempts mới áp Catch rules.

### 12.1 Retry theo loại lỗi

| Error | Nguyên nhân | Phương án |
| --- | --- | --- |
| **FC.ResourceThrottled** | Vượt concurrency | Retry với backoff, xem downstream quotas |
| **FC.ResourceExhausted** | FC thiếu capacity | Bounded retry/escalate, xem capacity |
| **FC.InternalServerError** | Lỗi dịch vụ tạm | Retry có kiểm soát |
| **FnF.TaskTimeout** | Một state quá thời gian cho phép | Điều tra timeout và trạng thái side effect |
| **FnF.Timeout** | Toàn execution timeout | Runbook cấp workflow, không retry vô hạn |
| **Business.InvalidOrder** | Đơn không hợp lệ | **Không retry kỹ thuật**; reject có kiểm toán |
| **Business.InsufficientStock** | Hết hàng | Phát business rejection, không retry không giới hạn |
| **HTTP 429/5xx** | Throttling/outage ở HTTP service | Backoff/jitter; honor rate limits |
| **Payment.Ambiguous** | Timeout sau khi gateway có thể đã thu tiền | Query status theo idempotency key trước khi retry |

**FnF.ALL** là wildcard để catch all; đặt sau các errors cụ thể. Không mặc định retry **FnF.ALL** trên các state có side effects không idempotent, vì sẽ gọi lại payment/issue coupon/shipment sau khi một lần trước đã thực thi.

### 12.2 FDL Task với Retry và Catch

~~~yaml
Type: StateMachine
Name: task-retry-catch-lab
SpecVersion: v1
StartAt: CallValidationFunction
States:
  - Type: Task
    Name: CallValidationFunction
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      invocationType: Sync
      resourceArn: acs:fc:ap-southeast-1:ACCOUNT_ID:functions/validate-order/LATEST
      body:
        orderId: order-demo-1001
    Timeout: "20"
    Retry:
      - Errors:
          - FC.ResourceThrottled
          - FC.InternalServerError
        Description: TransientFCError
        MaxAttempts: 3
        IntervalSeconds: 2
        BackoffRate: 2.0
        MaxBackoffSeconds: 15
    Catch:
      - Errors:
          - Business.InvalidOrder
        Description: InvalidBusinessInput
        OutputConstructor:
          errorCode: InvalidOrder
          retryable: false
        Next: Rejected
      - Errors:
          - FnF.ALL
        Description: UnexpectedFailure
        OutputConstructor:
          errorCode: UnexpectedFailure
          retryable: false
        Next: Failed
    Next: Validated

  - Type: Succeed
    Name: Validated

  - Type: Succeed
    Name: Rejected

  - Type: Fail
    Name: Failed
    Code: ValidationTaskFailed
    Detail: unrecoverable task error in validation
~~~

**Trong Catch, OutputConstructor tạo dữ liệu gửi sang state kế tiếp.** Nếu thiếu, state nhận Catch có thể không còn input cần cho compensation (ví dụ reservationId), nên cần lưu state/outbox correlation ở RDS hoặc dựng error payload ổn định. Tên **Business.InvalidOrder** là **custom error contract**, FC function cần phát sinh lỗi tương ứng được CloudFlow nhận dạng; không phải mã CloudFlow built-in.

### 12.3 Backoff và retry budget

Ví dụ một Task với 3 retries và backoff khởi đầu 2 giây, nhân 2, có thể tạo các khoảng **2, 4, 8 giây** trước các lần chạy lại, tùy cách engine tính attempts. Tối đa thời gian bao gồm **mỗi attempt execution duration + backoff intervals**; timeout state/flow và FC timeout phải được đặt thống nhất.

Nếu 1.000 Executions cùng gọi FC bị 429 rồi mỗi execution retry ngay lập tức, retry storm có thể khiến sự cố kéo dài. Áp dụng **bounded concurrency, jitter ở service/queue tầng dưới, rate limit**, không chỉ tăng MaxAttempts. CloudFlow cung cấp BackoffRate/MaxBackoffSeconds nhưng **không giả định mọi retry policy tự có jitter**.

### 12.4 Catch không mặc định thực hiện rollback

~~~text
ReserveInventory succeeded (RDS committed reservation)
CapturePayment failed (provider unavailable)
Catch → CompensationFunction

CompensationFunction must:
  - Locate reservation by reservationId
  - Check current state and deadline
  - Release reservation exactly once
  - Record compensation outcome in durable DB
  - Emit alert if release fails repeatedly
~~~

Nếu một **Parallel** state có nhánh thành công trước khi nhánh khác thất bại, Catch tại Parallel không tự hoàn tác nhánh đã thành công. Cần biết **nhánh nào đã commit** và điều phối reverse actions phù hợp.

## 13. Saga compensation: điều phối transaction phân tán

Một Order workflow có các bước:

~~~text
T1: Reserve inventory
T2: Capture payment
T3: Create shipment
T4: Send confirmation
~~~

Các bước có thể commit ở **những database và nhà cung cấp khác nhau**. CloudFlow không thể dùng một transaction RDS duy nhất bao phủ toàn bộ. **Saga** biến mỗi bước thành một **local transaction**, đi kèm **compensation** khi bước sau không thể hoàn tất.

### 13.1 Bảng thao tác và compensation

| Forward step | Tác động đã commit | Compensation cần thiết | Lưu ý |
| --- | --- | --- | --- |
| ReserveInventory | Stock đã được giữ cho order | ReleaseReservation | Nếu hàng đã được giao thì có thể không release đơn giản |
| CapturePayment | Payment gateway xác nhận capture | RefundPayment hoặc void theo trạng thái | Hoàn tiền có thể bất đồng bộ, không luôn thành công |
| CreateShipment | Đối tác nhận yêu cầu giao | CancelShipment nếu còn cho phép | Carrier có thể đã lấy hàng |
| SendNotification | Email/SMS được gửi | Không thể thật sự unsend | Phát correction notice nếu cần |

**Compensation không phải ACID rollback.** Một refund có thể mất vài ngày, API đối tác không hỗ trợ cancel, hoặc tác vụ đã gây tác động vật lý không đảo ngược. Saga cần **business owner, trạng thái COMPENSATING/COMPENSATED/MANUAL_REVIEW** và các quy tắc escalation.

### 13.2 Thứ tự compensation đảo chiều

~~~mermaid
flowchart TD
  START["OrderCreated"] --> RES["ReserveInventory"]
  RES --> PAY["CapturePayment"]
  PAY --> SHIP["CreateShipment"]
  SHIP --> DONE["COMPLETED"]
  RES -. "Failure before reserve commit" .-> REJECT["REJECTED"]
  PAY -. "Failure after reserve" .-> REL["ReleaseReservation"]
  SHIP -. "Failure after payment" .-> REF["RefundOrVoidPayment"]
  REF --> REL
  REL --> COMP["CANCELLED/COMPENSATED"]
  REF -. "Compensation failed" .-> REVIEW["MANUAL_REVIEW + alert"]
  REL -. "Compensation failed" .-> REVIEW
~~~

Đường khi shipment thất bại thường **refund/void rồi release inventory** theo chính sách, nhưng thứ tự và các điều kiện có thể khác tùy business. Đừng thực hiện release nếu warehouse đã pick/ship goods mà không qua workflow hủy.

### 13.3 Ba nguyên tắc an toàn

1. **Mỗi forward Task có idempotency key**, ví dụ orderId + operationType + operationVersion; không tạo key mới mỗi retry.
2. **Mỗi compensation Task cũng idempotent** và kiểm tra trạng thái. Hai lần gọi ReleaseReservation phải kết quả tương đương một lần.
3. **Trạng thái canonical nằm trong RDS/engine transaction phù hợp**, không chỉ JSON execution context. Workflow history giúp điều phối/quan sát; không thay ledger, payment records, inventory locks.

### 13.4 Nếu timeout ngay sau khi đã charge tiền

~~~text
CloudFlow → FC CapturePayment
  FC → PaymentGateway: charge(orderId, idempotencyKey)
  Gateway commits charge
  Network response lost
  CloudFlow sees timeout
~~~

**Không gọi lại charge một cách mù quáng** dù CloudFlow Retry được bật. FC phải gửi **cùng payment idempotency key** hoặc trước hết tra cứu transaction status; nếu kết quả ambiguous, đặt business state **PAYMENT_RECONCILING**. Nếu không có cơ chế này, cùng một execution có thể gây double charge.

## 14. Transactional Outbox và Execution identity

Giả sử Spring Boot ghi RDS order rồi gọi CloudFlow StartExecution:

~~~text
1. INSERT order + COMMIT
2. Call StartExecution
   └── CloudFlow service unavailable
3. Order được tạo nhưng workflow không chạy
~~~

Nếu đảo thứ tự, workflow có thể chạy cho order **chưa commit**. Một **transactional outbox** giải quyết khoảng trống bằng cách ghi **Order + OutboxEvent trong cùng transaction**. Một relay đọc outbox và StartExecution một cách retry-safe.

### 14.1 RDS schema minh họa

~~~sql
-- MySQL lab only, không áp thẳng lên bảng production.
CREATE TABLE orders_demo (
  order_id VARCHAR(64) PRIMARY KEY,
  status VARCHAR(32) NOT NULL,
  version BIGINT NOT NULL,
  total_vnd DECIMAL(18,2) NOT NULL
);

CREATE TABLE order_workflow_outbox_demo (
  event_id VARCHAR(128) PRIMARY KEY,
  order_id VARCHAR(64) NOT NULL,
  execution_name VARCHAR(128) NOT NULL UNIQUE,
  action_type VARCHAR(64) NOT NULL,
  created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
  dispatched_at TIMESTAMP(6) NULL,
  last_error VARCHAR(255) NULL
);
~~~

**Không lưu thông tin thẻ thanh toán, token approval hoặc mật khẩu FC trong outbox.** Giữ các business identifiers và metadata cần thiết.

### 14.2 Commit cùng transaction

~~~sql
START TRANSACTION;
INSERT INTO orders_demo (order_id,status,version,total_vnd)
VALUES ('order-demo-1001','PENDING',1,150000);
INSERT INTO order_workflow_outbox_demo
  (event_id,order_id,execution_name,action_type)
VALUES
  ('evt-order-demo-1001-v1','order-demo-1001',
   'exec-order-demo-1001-v1','START_ORDER_FLOW');
COMMIT;
~~~

Outbox relay cần **lease/claim policy, retry backoff, pending-age alert, maximum concurrency và audit**. Khi gọi StartExecution lỗi do mạng, relay không biết chắc request đã được CloudFlow nhận. Trước khi gọi lại, dùng **deterministic execution name** và lookup/trạng thái.

### 14.3 Semantics của Execution Name

Theo [StartExecution API](https://www.alibabacloud.com/help/en/serverless-workflow/latest/api-fnf-2019-03-15-startexecution) cập nhật 10/2026 cho **Standard mode**:

- Nếu **không truyền ExecutionName**, dịch vụ tự tạo tên.
- Nếu **cùng ExecutionName đang chạy**, API không tạo lần chạy mới mà trả lại execution đang chạy.
- Nếu **cùng ExecutionName đã kết thúc** (Succeeded/Failed), API có thể trả **ExecutionAlreadyExists**.
- Nếu chưa tồn tại, một execution mới được khởi tạo.

Do vậy **StartExecution có tính chất chống tạo trùng theo ExecutionName trong phạm vi được công bố**, nhưng **không thay business idempotency**: một order có thể có nhiều event versions/flows khác nhau, và execution đã kết thúc không tự chạy lại chỉ vì client retry. Đặt naming strategy rõ: **orderId + workflowAction + version** và có bảng correlation.

### 14.4 Idempotent FC handler

Mỗi Task side-effectful phải thực hiện:

~~~text
handle(workflowExecutionId, orderId, operationId):
  authenticateCaller()
  validateBusinessState()
  BEGIN DB TRANSACTION
    SELECT operation ledger by operationId
    if applied:
       return storedResult
    validate expected orderVersion/state
    apply local transaction
    INSERT operation ledger (operationId, result, committedAt)
  COMMIT
  return result
~~~

**Operation ledger** nên có unique key và kiểm tra transaction atomic. Nếu remote payment gateway có idempotency key, dùng cùng operationId khi retry; nếu nó không hỗ trợ idempotency, phải có reconciliation + manual review cho ambiguous responses. Workflow step state có thể bị chạy lại, nhất là ở **Standard at-least-once mode**.

## 15. Thiết kế workflow đơn hàng đầy đủ

### 15.1 Event/state model

~~~text
Order states:
  PENDING → RESERVED → PAYMENT_CAPTURED → SHIPMENT_CREATED → COMPLETE
           └── REJECTED / CANCEL_PENDING / MANUAL_REVIEW

Workflow orchestration:
  ValidateOrder
   ↓
  ReserveInventory
   ↓
  CapturePayment
   ↓
  CreateShipment
   ↓
  SendConfirmation
   ↓
  Complete

Catch failure branches:
  ReserveInventory failure → business rejection/manual review
  CapturePayment failure → release reservation
  CreateShipment failure → refund/void payment then release reservation
  Compensation failure → MANUAL_REVIEW + alert
~~~

Để đảm bảo **nhiều Executions không cùng thao túng một order**, RDS aggregate phải có version/unique operation record và chỉ cho một state transition hợp lệ. ExecutionName unique không khóa được tất cả các workflow khác nhau có cùng orderId.

### 15.2 Skeleton FDL của happy path và compensation

~~~yaml
# SKELETON: cần thay Account ID, FC names, role,
# payload mapping, error codes và business contracts trước khi deploy.
Type: StateMachine
Name: order-saga-lab
SpecVersion: v1
StartAt: ReserveInventory
States:
  - Type: Task
    Name: ReserveInventory
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      invocationType: Sync
      resourceArn: acs:fc:ap-southeast-1:ACCOUNT_ID:functions/reserve-inventory/LATEST
      body:
        orderId: order-demo-1001
        operationId: order-demo-1001-reserve-v1
    Retry:
      - Errors:
          - FC.ResourceThrottled
          - FC.InternalServerError
        Description: RetryInventoryTransient
        MaxAttempts: 2
        IntervalSeconds: 3
        BackoffRate: 2.0
    Catch:
      - Errors:
          - FnF.ALL
        Description: ReserveFailed
        OutputConstructor:
          reason: ReserveUnavailable
        Next: NeedManualReview
    Next: CapturePayment

  - Type: Task
    Name: CapturePayment
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      invocationType: Sync
      resourceArn: acs:fc:ap-southeast-1:ACCOUNT_ID:functions/capture-payment/LATEST
      body:
        orderId: order-demo-1001
        operationId: order-demo-1001-payment-v1
    Catch:
      - Errors:
          - FnF.ALL
        Description: PaymentFailed
        OutputConstructor:
          reason: PaymentNotConfirmed
        Next: ReleaseInventory
    Next: CreateShipment

  - Type: Task
    Name: CreateShipment
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      invocationType: Sync
      resourceArn: acs:fc:ap-southeast-1:ACCOUNT_ID:functions/create-shipment/LATEST
      body:
        orderId: order-demo-1001
    Catch:
      - Errors:
          - FnF.ALL
        Description: ShipmentFailed
        OutputConstructor:
          reason: ShipmentUnavailable
        Next: RefundPayment
    Next: Complete

  - Type: Task
    Name: RefundPayment
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      invocationType: Sync
      resourceArn: acs:fc:ap-southeast-1:ACCOUNT_ID:functions/refund-payment/LATEST
      body:
        orderId: order-demo-1001
    Catch:
      - Errors:
          - FnF.ALL
        Description: RefundFailed
        Next: NeedManualReview
    Next: ReleaseInventory

  - Type: Task
    Name: ReleaseInventory
    Action: FC:InvokeFunction
    TaskMode: RequestComplete
    Parameters:
      invocationType: Sync
      resourceArn: acs:fc:ap-southeast-1:ACCOUNT_ID:functions/release-inventory/LATEST
      body:
        orderId: order-demo-1001
    Catch:
      - Errors:
          - FnF.ALL
        Description: ReleaseFailed
        Next: NeedManualReview
    Next: Cancelled

  - Type: Succeed
    Name: Complete

  - Type: Succeed
    Name: Cancelled

  - Type: Fail
    Name: NeedManualReview
    Code: SagaRequiresAttention
    Detail: compensation or forward task could not complete
~~~

**Đây là skeleton về cơ chế điều hướng, không phải workflow có thể triển khai production mà không chỉnh sửa.** Input body đang là **static lab data**; khi dùng cho nhiều orders cần **InputConstructor/Parameters JSONPath mapping** từ execution input và outputs của Task trước, pin FC aliases/roles. Cần phân biệt **PaymentNotConfirmed** với payment definitively not captured; nếu timeout ambiguous, việc tự release inventory trước khi đối soát có thể sai business.

### 15.3 Những lỗ hổng còn phải đóng trước production

- ReserveInventory phải trả **reservationId**; ReleaseInventory phải nhận đúng reservationId, không chỉ orderId nếu một order có nhiều attempts.
- CapturePayment phải trả **paymentId, gateway status, idempotencyKey**; RefundPayment chỉ gọi khi payment thực sự captured.
- CreateShipment phải biết đã tạo vận đơn chưa (timeout có thể là accepted); CancelShipment cần xử lý nếu việc tạo vận đơn thực tế đã thành công.
- Catch path phải **giữ correlation IDs, step outcome** trong durable RDS hoặc qua OutputConstructor được test, không chỉ hardcode reason.
- NeedManualReview phải có **persisted incident record/notification**, không chỉ Fail state mà không ai được báo.
- Retry cần business-specific errors, Timeout cho từng Task và bù trừ, thay vì catch-all cho mọi sự cố.
- Execution/Task results phải che PII và payment tokens trong lịch sử/logs.

### 15.4 Chọn choreography cho notifications

**SendConfirmation** không cần chặn việc hoàn tất charge/ship khi chỉ gửi email marketing. Có thể phát **OrderCompleted** qua EventBridge/ApsaraMQ sau khi canonical state COMMITTED, rồi downstream gửi notification với at-least-once/idempotency riêng. Đừng làm toàn bộ order flow Failed chỉ vì SMTP provider tạm lỗi, trừ khi thông báo là yêu cầu pháp lý/kinh doanh bắt buộc để hoàn tất.

## 16. Kích hoạt Execution qua API và thiết kế API Gateway

CloudFlow cho phép chạy thủ công trong Console, gọi SDK/CLI/OpenAPI hoặc nhận lịch/sự kiện qua EventBridge. Về mặt API:

| Cơ chế | Hành vi | Phù hợp |
| --- | --- | --- |
| **StartExecution** | Bắt đầu execution **bất đồng bộ**, trả thông tin execution và dùng DescribeExecution để theo dõi; tài liệu 10/2026 ghi hỗ trợ **Standard** | Đơn hàng dài, Saga, approval |
| **StartSyncExecution** | Chạy **đồng bộ**, đợi workflow trả kết quả; tính năng thuộc luồng **Express** theo docs mode | API orchestration ngắn |
| **DescribeExecution** | Lấy trạng thái/output/execution metadata | Poll status, recovery/reconciliation |
| **GetExecutionHistory** | Xem lịch sử step transitions/events khi được mode hỗ trợ | Root-cause analysis, audit |
| **StopExecution** | Đề nghị dừng execution theo API | Huỷ workflow, nhưng phải kiểm tra downstream effects |

Không dùng StartExecution và StartSyncExecution thay thế tên tùy tiện; mode hỗ trợ **khác nhau**. [Execute a workflow](https://www.alibabacloud.com/help/en/serverless-workflow/latest/execution-process) và [StartExecution API](https://www.alibabacloud.com/help/en/serverless-workflow/latest/api-fnf-2019-03-15-startexecution).

### 16.1 Mẫu lệnh Alibaba Cloud CLI cho Standard

~~~bash
# Ví dụ ở CLI môi trường lab đã có RAM credentials dạng role/STS.
# Thay FlowName và ExecutionName bằng định danh thật.
# Tên execution phải tuân quota và quy tắc uniqueness của CloudFlow.
aliyun fnf StartExecution \
  --FlowName order-saga-lab \
  --ExecutionName exec-order-demo-1001-v1 \
  --Input '{"orderId":"order-demo-1001","requestId":"req-demo-1"}'

# Thay tên workflow/execution thật để kiểm tra.
aliyun fnf DescribeExecution \
  --FlowName order-saga-lab \
  --ExecutionName exec-order-demo-1001-v1
~~~

**Không hardcode AccessKey ID/Secret trên CLI.** Dùng CLI profile/STS/instance role theo cơ chế được hỗ trợ và quyền **fnf:StartExecution, fnf:DescribeExecution** trong phạm vi workflow cho phép. API uses authenticated RPC/HTTPS endpoint theo region, ví dụ **{region-id}.fnf.aliyuncs.com**, không tự dựng unauthenticated URL từ browser. [Make CloudFlow API requests](https://www.alibabacloud.com/help/en/serverless-workflow/latest/call-method).

### 16.2 REST API trước một Standard workflow

~~~mermaid
sequenceDiagram
    participant CL as Client
    participant API as Spring Boot API
    participant DB as RDS + Outbox
    participant CF as CloudFlow Standard
    participant WK as Outbox Relay
    CL->>API: POST /orders (Idempotency-Key)
    API->>DB: Insert order + outbox in one transaction
    DB-->>API: Commit
    API-->>CL: 202 Accepted + orderId + status URL
    WK->>DB: Read pending outbox
    WK->>CF: StartExecution deterministic name
    CF-->>WK: Execution info / existing execution
    CL->>API: GET /orders/{id}/status
    API->>DB: Read canonical status
    DB-->>API: PENDING / RESERVED / COMPLETE
    API-->>CL: Current business status
~~~

Một **202 Accepted** ở Spring Boot là thông báo **đã tiếp nhận yêu cầu có trách nhiệm xử lý**, không phải lời hứa CloudFlow đã hoàn tất; API phải có outbox relay, status endpoint và retry policy. **Đừng trả 200 PAYMENT_CAPTURED** ngay sau StartExecution nếu payment chưa commit.

### 16.3 Hợp đồng API minh họa

~~~http
POST /orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-request-abc

{"items":[{"sku":"sku-demo-1","quantity":2}],"currency":"VND"}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /orders/order-demo-1001/status
Content-Type: application/json

{"orderId":"order-demo-1001","status":"PENDING","requestId":"req-demo-1"}
~~~

~~~http
GET /orders/order-demo-1001/status HTTP/1.1
Authorization: Bearer <CLIENT_TOKEN>
~~~

~~~json
{
  "orderId": "order-demo-1001",
  "status": "PAYMENT_RECONCILING",
  "updatedAt": "2026-11-29T05:00:00Z",
  "retryable": false
}
~~~

**Những HTTP snippets là mẫu hợp đồng Spring Boot**, không phải response tự động của CloudFlow. Tránh trả **execution ARN**, step error stack, raw payment result hoặc task token cho khách hàng; backend dùng execution ID để tra cứu nội bộ.

### 16.4 Đồng bộ Express và deadline API

Với Express, dùng StartSyncExecution theo SDK chính thức nếu cần trả kết quả nhanh, nhưng phải đặt **end-to-end timeout** dưới giới hạn API Gateway/client, CloudFlow Express và downstream. Nếu HTTP client timeout trong khi Express đang thực thi, **đừng tự retry POST không có idempotency**; client có thể tạo duplicate effects. Với tác vụ dài, chọn Standard + 202/status polling hoặc websocket/event callback.

## 17. Trigger từ EventBridge, OSS, MQ và timer

### 17.1 Luồng EventBridge scheduling

CloudFlow có **Workflow Scheduling**, dựa trên **EventBridge rules/sources** để khởi tạo executions. Nguồn có thể gồm:

- **Scheduled trigger** (fixed cycle hoặc cron);
- **Cloud service events** như ECS, OSS và các sự kiện quản trị được hỗ trợ;
- **Custom events** qua EventBridge event bus;
- **Event streams** như RocketMQ, Kafka, RabbitMQ, Simple Message Queue, SLS, DTS tùy loại connector/region;
- **HTTP/HTTPS schedule** có access controls theo tài liệu.

**EventBridge chỉ định một lần delivery/trigger không bảo đảm business exactly-once.** Event có thể bị gửi lại; dùng **idempotent StartExecution naming** và RDS unique requestId để tránh tạo thêm Saga.

### 17.2 EventBridge schedule không đồng nghĩa một cron trong process

~~~mermaid
flowchart LR
  TIMER["EventBridge cron"] --> EVENT["CloudEvent + UserData"]
  OSS["OSS ObjectCreated event"] --> RULE["EventBridge rule/stream"]
  EVENT --> EXEC["CloudFlow Execution"]
  RULE --> EXEC
  EXEC --> FC["Function Compute"]
  FC --> LAKE["OSS/RDS result"]
  EXEC --> OBS["Execution Records + alerts"]
~~~

Theo [Time-based scheduling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/timing-scheduling) cập nhật 09/2026, màn hình CloudFlow có thể tạo **Scheduled Trigger** qua EventBridge. Cần bật EventBridge, cấp role phù hợp và hiểu quotas event buses/rules.

### 17.3 Cron theo múi giờ

Ví dụ chạy xử lý đối soát mỗi ngày lúc **02:00 giờ Việt Nam (GMT+7)**:

~~~text
CloudFlow scheduling UI (requirements):
  ScheduleType = Scheduled Trigger
  TriggerCycle = Custom Cron
  TimeZone = GMT+7:00
  CronExpression = 0 0 2 * * ?
  UserData = {"job":"daily-reconcile","environment":"lab"}
~~~

**Đây là phiếu nhập thông số, không phải JSON OpenAPI request.** Cron của tính năng scheduling mới có **sáu trường** (second minute hour day-of-month month day-of-week). Cần xác minh Console time-zone setting, DST nếu có, sự kiện chạy trễ và idempotency nếu có duplicate. **Không trộn** hướng dẫn cron cũ dùng @every/CRON_TZ với giao diện scheduling mới nếu API/mode khác.

Khi EventBridge kích hoạt Schedule, **Execution input thường là CloudEvents envelope**, trong đó payload custom nằm ở **data.UserData**. Vì vậy một FDL dự kiến input **job** ở top-level sẽ không tìm thấy nếu chưa map từ **$Input.data.UserData.job**. [Scheduling payload format](https://www.alibabacloud.com/help/en/serverless-workflow/latest/timing-scheduling).

### 17.4 OSS event: tác vụ xử lý ảnh

1. OSS bucket private nhận object **media/raw/upload-123.jpg**.
2. OSS event được định tuyến qua **EventBridge** theo loại ObjectCreated phù hợp.
3. CloudFlow StartExecution dùng **bucket/key/version/checksum** làm input.
4. FC ValidateObject kiểm tra loại MIME, size, ownership và quyền xử lý.
5. Parallel hoặc Map gọi FC thumbnail, metadata extraction hoặc OCR theo loại tác vụ.
6. Commit metadata vào RDS; publish **MediaProcessed** event qua EventBridge.
7. Consumer ngoài flow có thể tạo search index hoặc gửi notification.

**Một object có thể được upload/overwrite nhiều lần.** Nếu chỉ dùng bucket+key mà không giữ version/checksum, retry có thể đọc phiên bản khác. Idempotency key cho media pipeline nên dựa trên **object identity + version/checksum + processing configuration version**.

### 17.5 EventBridge:PutEvents trong workflow

~~~yaml
Type: StateMachine
Name: eventbridge-publish-lab
SpecVersion: v1
StartAt: PublishEvent
States:
  - Type: Task
    Name: PublishEvent
    Action: EventBridge:PutEvents
    TaskMode: RequestComplete
    Parameters:
      id: evt-media-processed-demo-001
      source: demo.media-service
      type: demo.media.processed.v1
      eventBusName: media-events-lab
      subject: media/upload-123
      data:
        bucket: media-bucket-lab
        key: processed/upload-123.webp
    End: true
~~~

**Chỉ chạy sau khi đã có EventBridge bus và execution role có quyền Publish/PutEvents.** Với **RequestComplete**, một phản hồi thành công chỉ chứng minh EventBridge đã nhận yêu cầu; các downstream targets được xử lý **bất đồng bộ**. Với batch PutEvents cần kiểm tra **FailedEntryCount và EntryList**, không xem HTTP-level success là mọi event thành công. [EventBridge integration](https://www.alibabacloud.com/help/en/serverless-workflow/latest/integrated-event-bus-eventbridge).

### 17.6 HTTP schedule và các vấn đề xác thực

CloudFlow có EventBridge **HTTP/HTTPS Events scheduling** theo [EventBridge event schedules](https://www.alibabacloud.com/help/en/serverless-workflow/latest/eventbridge-event-scheduling). Màn hình có các tùy chọn security như **None**, **IP CIDR block** hoặc **secure domain** theo loại trigger.

**Không chọn None cho endpoint công khai xử lý payment/provision resources** nếu không có lớp xác thực khác. Ngoài CIDR/domain filtering, dùng API Gateway/WAF, auth signature, replay window, secret rotation và application validation phù hợp. Mọi event từ Internet phải được coi là **untrusted input**.

## 18. RAM execution role, FC permissions và boundary mạng

### 18.1 Ai được gọi cái gì?

| Principal | Quyền cần | Không nên cấp |
| --- | --- | --- |
| CloudFlow operator/CI | Tạo/sửa/list/execute flows theo resource scope | FullAccess toàn account nếu không cần |
| **CloudFlow execution role** | Invoke FC/APIs/PutEvents trên resources đã duyệt | Alibaba Cloud AdministratorAccess |
| FC runtime role | RDS credentials/Secrets Manager/OSS/MQ APIs trong scope function | Quyền sửa mọi CloudFlow flows |
| API backend ECS/ACK role | StartExecution/DescribeExecution flow được phép | Quyền invoke mọi FC/đọc mọi execution |
| EventBridge trigger role | Quyền bắt đầu flow được chỉ định | Quyền thay đổi role trust hoặc RDS data |
| Auditor | Read-only execution history/config | StopExecution, UpdateFlow, AccessKey management |

CloudFlow sử dụng **RAM execution role** để thay mặt workflow gọi cloud services. Khi tạo role, trusted service phải là CloudFlow/Function Flow theo RAM Console và **trust policy chính xác** do tài liệu hướng dẫn. Policy có thể giới hạn action như **fc:InvokeFunction**, **fnf:StartExecution**, **mns:SendMessage** trên resource ARN. [Execution role](https://www.alibabacloud.com/help/en/serverless-workflow/latest/create-exxcution-fole).

### 18.2 Hai tầng identity riêng

~~~mermaid
flowchart TB
  USER["Authenticated API caller"] --> BACK["Spring Boot on ECS/ACK"]
  BACK --> ROLE1["App RAM role: fnf Start/Describe only"]
  ROLE1 --> CF["CloudFlow execution"]
  CF --> ROLE2["CloudFlow execution role"]
  ROLE2 --> FC["Invoke approved FC functions"]
  ROLE2 --> EB["PutEvents on approved EventBridge bus"]
  FC --> RUNTIME["FC runtime role"]
  RUNTIME --> DB["RDS credentials from approved secret source"]
  RUNTIME --> OSS["Scoped OSS prefix access"]
~~~

**CloudFlow execution role không thay FC runtime role.** CloudFlow cần quyền **invoke function**; FC function bên trong cần credentials/quyền riêng để mở RDS, OSS hoặc MQ. FC không tự có quyền RDS chỉ vì CloudFlow role được cấp quyền tạo execution.

### 18.3 Least privilege theo nhiệm vụ

- Flow chỉ gọi **validate-order** và **reserve-inventory** thì chỉ cấp quyền invoke các functions đó, không cấp **fc:* trên mọi resource**.
- Flow chỉ ghi EventBridge bus **order-events** thì giới hạn **PutEvents** tới bus mục tiêu.
- FC upload image chỉ đọc **raw prefix** và ghi **processed prefix**, không OSS FullAccess cho mọi bucket.
- Tách **dev/staging/prod** ở roles, resource groups, event buses và secret stores; không dùng shared execution role cho mọi workflow không liên quan.
- Giới hạn quyền **UpdateFlow/StopExecution** vì thay đổi definition hoặc dừng Saga có thể ảnh hưởng business transactions.
- Dùng **ActionTrail/RAM auditing**, kiểm tra ai đổi role, flow definition, CloudFlow trigger và FC function alias.

### 18.4 VPC/TLS, secrets và payload hygiene

**CloudFlow là managed orchestrator**, không phải Pod trong một vSwitch của ứng dụng. Một Task gọi FC hoặc HTTP có network path và endpoint rules riêng. Đừng giả định **mọi HTTP:Request đều có thể truy cập private RDS IP**; với RDS/private dependencies, thường đặt FC hoặc ECS/ACK service trong VPC làm adapter, rồi CloudFlow invoke FC. Kiểm tra VPC access theo đúng integration/region.

- Tất cả endpoint public phải dùng HTTPS/TLS và auth phù hợp.
- Database passwords và partner API keys nằm trong secret store, không nằm trong YAML Flow Definition hoặc Execution inputs.
- CloudFlow history có thể lưu **state inputs, outputs và errors**; tránh PII/payment card numbers, access tokens, callback task tokens.
- Nếu xử lý dữ liệu nhạy cảm, truyền **opaque IDs** và để FC truy vấn từ RDS bằng principal được cấp quyền.
- Dùng **token/callback expiry** và kiểm tra reviewer role để tránh attacker giả mạo approval.
- Review **cross-region data transfer và residency** nếu CloudFlow/FC/RDS/OSS không cùng region.

## 19. Observability: execution history khác business audit

CloudFlow quản lý **workflow execution state**; người vận hành còn phải thấy **business outcome** và **downstream health**. Có ba lớp quan sát:

1. **Execution/step-level:** WorkflowName, ExecutionName, Task Name, status, Start/End, transitions, retries, errors.
2. **Dependency-level:** FC invocation logs/duration/throttling, HTTP status/p99, RDS SQL errors/locks, EventBridge failed entries, OSS read/write.
3. **Business-level:** orderId, canonical state/version, paymentId, reservationId, fulfilled orders, compensations chưa hoàn tất.

### 19.1 GetExecutionHistory và event types

Theo [Differences between old and new CloudFlow](https://www.alibabacloud.com/help/en/serverless-workflow/latest/differences-and-compatibility-between-old-and-new-versions-of-serverless), FDL mới có execution events như:

| Event | Ý nghĩa thực tiễn |
| --- | --- |
| **StateEntered** | Input state nhận được từ bước trước |
| **StateStarted** | State chuẩn bị chạy sau khi xử lý input |
| **StateSucceeded** | State đã hoàn thành, output được chuyển tới bước sau |
| **StateFailed** | Step lỗi, cần xem Retry/Catch |
| **StateTimedOut** | Timeout tại state |
| **StateAborted** | State bị hủy |
| **TaskSucceeded** | Integrated service call thành công ở tầng Task |
| **TaskFailed** | Integrated service call thất bại |

Một **TaskSucceeded** gọi EventBridge:PutEvents không chứng minh rằng email đã được gửi; một **StateSucceeded** gọi FC có thể chứng minh FC trả OK, nhưng business commit phải được kiểm tra bằng DB record và idempotency ledger.

### 19.2 Correlation IDs và log fields

~~~json
{
  "service": "order-orchestrator",
  "flow": "order-saga-v1",
  "executionName": "exec-order-demo-1001-v1",
  "orderId": "order-demo-1001",
  "requestId": "req-demo-1",
  "currentState": "CapturePayment",
  "taskAttempt": 2,
  "operationId": "order-demo-1001-payment-v1",
  "businessState": "PAYMENT_RECONCILING",
  "durationMs": 1420,
  "traceId": "trace-demo-001",
  "result": "RETRYING"
}
~~~

**Không đưa raw payment gateway payload, access tokens, PII hoặc task callback token vào SLS/log output.** Các IDs cần có access scope, retention và data masking. Dùng traceId để nối API Gateway → Spring Boot → Outbox Relay → CloudFlow → FC → RDS/Partner API.

### 19.3 Các dashboards tối thiểu

| Dashboard | Chỉ số | Dấu hiệu nguy hiểm |
| --- | --- | --- |
| Workflow health | Execution start rate, Running/Succeeded/Failed, timeout | Failed tăng nhanh, Running lâu |
| Task transitions | Retry attempts, Catch count, most failed state | CapturePayment/FC throttle tăng |
| Latency | End-to-end p50/p95/p99, state durations | p99 vượt SLA hoặc chờ approval quá hạn |
| Backlog | Pending outbox age, unstarted orders, waiting callbacks | DB có order nhưng không có execution |
| FC/downstream | Invocation errors, throttling, cold-start latency | Retry storm, queue saturation |
| Saga correctness | Uncompensated reservations, ambiguous payments, stuck MANUAL_REVIEW | State bị kẹt dù flow Failed |
| Fan-out | Map items, failed items, concurrency | Quota exhaustion, nhiều partial failures |
| Cost | Step transitions, FC billed duration, HTTP/API calls, SLS ingest | Retry/Map nhân nhiều chi phí |

**Tên metric có sẵn khác nhau theo CloudMonitor/SLS/region và workflow mode.** Nếu chỉ số như **uncompensated_reservations_total** không phải built-in, phải **instrument từ ứng dụng/RDS reconciliation job**. Cảnh báo business cần chạy độc lập với trạng thái của workflow engine.

### 19.4 Runbook tìm một execution lỗi

~~~text
OrderId / RequestId / ExecutionName
    ↓
CloudFlow Execution Records / DescribeExecution
    ↓
State trước khi lỗi + Retry/Catch/Timeout result
    ↓
FC invocation ID / HTTP request ID / service logs
    ↓
RDS transaction log + outbox + operation ledger
    ↓
Xác định side effect đã commit hay chưa
    ↓
Replay idempotent / compensation / manual review
    ↓
Business reconciliation + close incident
~~~

Không dùng **StopExecution** như cách xóa dấu vết lỗi. Dừng workflow không xóa RDS effects, không đảm bảo hủy external payments, và không thay runbook compensation.

## 20. Concurrency, quotas và backpressure

### 20.1 CloudFlow scale-out không bảo đảm downstream cũng scale

Theo tài liệu mode 2026, Standard có giới hạn khởi chạy tham khảo **100 QPS**, Express **1.000 QPS** mặc định; cả hai có concurrency giới hạn. Nhưng giả sử RDS chỉ chịu **300 concurrent writes**, FC gọi 1.000 executions/giây có thể tạo **connection storms** và tăng timeout.

~~~text
Example:
  200 order executions/s
  Each execution calls 3 FC tasks
  Average DB write duration/task = 100 ms

Approximate concurrent DB operations at steady state:
  200 × 3 × 0.1 = 60 in-flight writes

With 10x burst + retries:
  Potential > 600 in-flight writes before throttling;
  RDS pool/locks/IOPS may become bottleneck.
~~~

Ví dụ **Little's Law** đơn giản giả định arrivals/processing ổn định, không phải capacity guarantee. Map fan-out và Parallel có thể nhân số API calls cùng lúc; đặt **MaxConcurrency, FC concurrency/instance limits, queue depth, retry policy và DB pool** có ràng buộc.

### 20.2 Bảo vệ các tài nguyên

| Downstream | Cơ chế kiểm soát |
| --- | --- |
| FC | Reserved/maximum concurrency, timeouts, rate limits tùy edition |
| RDS/PolarDB | Connection pools, transaction duration, indexes, lock wait limits |
| OSS | Request quotas, batch size, object prefixes, lifecycle |
| API đối tác | Client rate limit, retry-after, idempotency, circuit breaker |
| EventBridge/MQ | Source/target throughput, retries, DLQ, message retention |
| CloudFlow Map | **MaxConcurrency**, distributed mode, fault-tolerance policy |
| Cron triggers | Tránh overlapping runs, deterministic execution name/window lock |

### 20.3 Một cron job bị overlap

Một workflow chạy **daily reconciliation** lúc 02:00 nhưng mất **3 giờ**, hôm sau hoặc do người dùng bấm Run có thể tạo một execution mới xử lý cùng dataset. Cần **business date + unique run lock/lease tại RDS**, dùng deterministic ExecutionName và idempotent processing. CloudFlow workflow mode/start API không tự khóa **cùng business date trên nhiều flow versions**.

### 20.4 Backpressure qua ApsaraMQ

Đối với bước xử lý lớn, thay vì mỗi Execution mở một FC đồng thời, có thể:

1. CloudFlow tạo **job request** gửi vào ApsaraMQ/SMQ.
2. Worker pool có giới hạn concurrency xử lý message.
3. Worker commit result và gọi **ReportTaskSucceeded/Failed** bằng callback token khi workflow Standard đang chờ, nếu integration hỗ trợ.
4. CloudFlow tiếp tục dựa trên outcome, không poll 1 lần/giây.

Phải bảo vệ **task token**, idempotent MQ consumer, DLQ, callback expiry và correlation. Worker crash sau commit trước callback phải có **reconciliation**; callback retry không được nhân đôi side effects.

## 21. Chi phí CloudFlow: step transitions và tổng chi phí luồng

CloudFlow tính phí **pay-as-you-go theo số step transitions**, không phải giá cố định cho mỗi workflow definition hay chỉ số phút workflow chờ. Tài liệu [CloudFlow billing overview](https://www.alibabacloud.com/help/en/serverless-workflow/latest/billing-billing) (06/2026) nêu số tham khảo:

- **5.000 step transitions miễn phí mỗi tháng cho mỗi Alibaba Cloud account**, kể cả RAM users.
- **0,25 USD / 10.000 step transitions**.
- Đây là số **tham khảo theo tài liệu**, giá/quotas cho sử dụng thương mại thực tế có thể khác vùng/tài khoản/thời điểm. Phải dùng billing calculator/console để dự toán chính thức.

### 21.1 Cách đếm transitions với các control states

| Workflow fragment | Transitions minh họa |
| --- | --- |
| 1 Pass → 1 Succeed | Khoảng 2 states đã chạy |
| 1 Choice với 3 branches, chỉ 1 nhánh Task được chọn | **1 Choice + 1 Task = 2** |
| 1 Parallel với 3 nhánh, mỗi nhánh 1 Task | **1 Parallel + 3 Task = 4** |
| 1 Map/Foreach với 4 items, mỗi item 1 Task | **1 Map + 4 Task = 5** |
| Retry/catch | Số thực tế phụ thuộc execution history và quy tắc billing của version/mode |

**Chỉ đếm nhánh thực sự chạy**, không tính tất cả branches không được chọn của Choice. Nested Maps/Parallel làm transitions tăng; phải xem **billing semantics cho state mode thực tế** thay vì chỉ đếm số ô trên canvas.

### 21.2 Ví dụ hóa đơn CloudFlow riêng

Giả sử **100.000 executions/tháng**, mỗi execution chạy trung bình **8 transitions**:

~~~text
Transitions = 100.000 × 8 = 800.000
Free transitions (theo mức tham khảo docs) = 5.000
Billable transitions = 795.000

Reference CloudFlow transition fee:
  795.000 / 10.000 × 0,25 USD
  = 19,875 USD/tháng

Chưa cộng:
  Function Compute invocations + billed duration
  RDS/PolarDB transactions/storage/backups
  EventBridge/API Gateway requests
  OSS IO/storage + cross-region egress
  SLS/CloudMonitor logs/traces
  Network/NAT/private connectivity fees
~~~

**19,875 USD** là **phép tính minh họa từ bảng giá tham khảo**, không phải báo giá thương mại hay tổng hóa đơn ứng dụng. Đừng dùng kết quả này để mua instance, vì FC/DB/network cost có thể lớn hơn nhiều.

### 21.3 Tại sao retry và fan-out làm tốn hơn?

Một Task cần retry 4 lần, hay Distributed Map chạy 10.000 items, tạo thêm executions/steps và các dịch vụ tích hợp còn tính phí độc lập. Tuy nhiên **giảm steps** bằng cách gộp mọi logic vào một FC khổng lồ cũng làm mất visibility, tách quyền và khả năng retry theo bước. Mục tiêu là **cost per business-verified outcome**, không chỉ cost per transition.

### 21.4 Theo dõi unit economics

~~~text
Cost_per_successful_order =
    CloudFlow step charges
  + FC / RDS / EventBridge / OSS / API Gateway / network / monitoring
  + retries / compensation / manual handling
  ---------------------------------------------------------------
  number of orders finalized and reconciled correctly
~~~

Tạo dashboard theo **flow version**, **task state**, **execution outcome** và **business success/failure**. Nếu một deployment làm số Retry tăng từ 0,1 lên 3 trung bình, bill và p99 có thể tăng dù tổng order count không đổi.

## 22. HA, DR và ranh giới durability

### 22.1 CloudFlow Standard checkpoint không thay backups

Standard lưu trạng thái execution/step để có thể phục hồi tiến trình theo dịch vụ, nhưng đây **không phải backup của RDS hoặc partner APIs**. Khi workflow thất bại sau khi ghi RDS, cần phục hồi từ canonical business state và operation ledger, không chỉ chạy lại một execution mới.

| Tầng | Cần bảo vệ | Phương án |
| --- | --- | --- |
| Workflow definition | YAML, version, role, alias | Git/IaC, change approval, rollback |
| Workflow execution | ExecutionName, state/history, callbacks | CloudFlow Standard, history retention, export metadata |
| Transactional DB | Orders, payments, reservations, outbox | RDS backups/PITR, tests, encryption |
| FC/runtime | Version/alias, dependencies, secrets | Immutable deployment, versioned artifacts |
| Partner side effects | Payment, shipment, refunds | Idempotency key, reconciliation, compensation |
| Object files | Input/output content | OSS versioning/lifecycle/SSE, checksum |
| Schedules and events | EventBridge rules, source configurations | IaC/config export, retry/DLQ, trigger monitoring |

### 22.2 Cross-region workflow có độ phức tạp riêng

CloudFlow execution ở một region có thể gọi resources vùng khác nếu tích hợp cho phép, nhưng **latency, data sovereignty, egress charges, IAM role và failure domain** phải được thiết kế. DR cần:

1. Có bản **workflow definition + resource mappings** tại region DR nếu được hỗ trợ.
2. Bảo vệ **RDS canonical state/outbox, OSS files và secrets** theo RPO/RTO.
3. Đảm bảo chỉ **một active sequencer/worker** tạo business operationId/version tại một thời điểm.
4. Khi chuyển region, xác định executions cũ còn chạy không và partner requests có đang inflight không.
5. Chỉ replay theo **idempotency/aggregate state**, không start lại toàn bộ Saga không kiểm tra.
6. Kiểm thử **payment captured but shipment unknown**, compensation pending và late callback.

**Hai flows ở hai regions không tự chia sẻ một execution-state store hoặc một distributed transaction.** Active-active cần coordination/fencing, không chỉ copy YAML và bật hai cron schedules.

### 22.3 Workflow definition update khi executions còn chạy

Trước khi sửa state names, task ARN hoặc Catch path:

- Xem executions đang Running/Waiting và behavior version pinning được tài liệu/SDK hỗ trợ.
- Deploy **new flow version hoặc new workflow name** cho traffic mới khi thay đổi phá tương thích.
- Giữ FC alias/function versions cũ cho executions cần resume.
- Không xóa task callback backend, tokens hoặc compensation function đang được execution cũ dùng.
- Rà soát schema evolution: input/output fields bắt buộc, enum state transitions và idempotency keys.
- Có rollback definition/alias và ghi change ticket.

**Workflow có thể vẫn Running dù application deploy mới**, nên backward compatibility quan trọng hơn một request HTTP đơn lẻ.

## 23. Runbook: lỗi thường gặp khi điều phối nhiều bước

| Triệu chứng | Lớp nghi ngờ | Cần kiểm tra |
| --- | --- | --- |
| Flow tạo thất bại vì YAML không hợp lệ | FDL cũ/mới bị trộn, StartAt/Next sai | Type: StateMachine, SpecVersion, Names, parser |
| Choice rẽ nhánh không đúng | JSONPath/field type, case-sensitive enum | Execution input, $Input, branch priority, Default |
| Map chạy ít items hơn số đầu vào | ItemsPath/MaxItems/filters | Array input, processor, item failure threshold |
| Parallel báo thành công nhưng data thiếu | Branch output/OutputConstructor | Branch0/Branch1 mapping, state output |
| FC InvokeFunction AccessDenied | Execution role RAM thiếu quyền | Role trust, fc:InvokeFunction, ARN đúng version |
| CloudFlow báo FnF.TaskTimeout | Step không trả trước timeout | FC duration, HTTP latency, timeout settings |
| Workflow báo FnF.Timeout | Toàn execution vượt thời hạn | Standard/Express duration, Wait/callback |
| FC.ResourceThrottled tăng | FC concurrency chưa đủ | Account/function quotas, Map fan-out, retries |
| HTTP request 200 nhưng nghiệp vụ sai | Transport success khác business success | Body status, partner reconciliation |
| FC Async trả accepted nhưng workflow chạy bước sau | RequestComplete chỉ đợi API response | Chuyển sang callback mode hỗ trợ |
| Custom callback không tiếp tục | Token sai/hết hạn, callback thiếu RAM | ReportTaskSucceeded/Failed, token store, timeout |
| Callback đến sau timeout | Execution/Task đã kết thúc | Late callback policy, manual review |
| StopExecution xong FC vẫn chạy | Cancel best-effort, external service detached | Underlying job status, cancel API, cleanup |
| Payment bị charge hai lần | Retry sau ambiguous response, thiếu idempotency | payment operationId, gateway transaction lookup |
| Reservation còn giữ sau Saga failed | Compensation chưa chạy/lỗi | RDS ledger, Catch path, release retry |
| API client nhận timeout, gửi tạo order lại | Thiếu API idempotency/outbox | Idempotency-Key, unique constraints |
| ExecutionAlreadyExists khi StartExecution | Tên execution đã kết thúc | Lookup prior outcome, không đổi tên tùy ý |
| Execution ID mới nhưng cùng order | Hai workflows/versions không có business lock | Aggregate version/fencing, outbox uniqueness |
| EventBridge schedule không chạy | Rule/bus quota, RAM, disabled trigger | Scheduling tab, EventBridge rules, logs |
| Scheduled flow chạy sai giờ | UTC/time-zone/cron mismatch | EventBridge TimeZone, six-field cron, DST |
| EventBridge task báo success, webhook chưa xử lý | PutEvents acknowledgment trước downstream | EventBridge target logs/retry, callback nếu cần |
| SLS/logs chứa secrets | Payload/headers được log mặc định/custom | Redaction, log retention, incident response |
| CloudFlow bill tăng | Excess transitions/retries/Map fan-out | Billing dimensions, workflow versions, state history |

### 23.1 Điều tra lỗi bằng thứ tự lớp

~~~text
Flow name + ExecutionName + mode + region
    ↓
FDL version / StartAt / current state / input mapping
    ↓
Execution history / Retry / Catch / timeout / state error
    ↓
Execution role / FC function ARN / API auth / VPC/TLS
    ↓
Downstream result: did RDS/payment/OSS/partner COMMIT?
    ↓
Business operation ledger / idempotency / outbox / gap
    ↓
Decide: safe retry, compensate, reconcile or manual review
    ↓
Verify outcome, close incident and adjust alerts
~~~

**Không mặc định retry một Task tiền bạc khi chưa biết side effect đã commit chưa.** Nếu không thể xác định, giữ trạng thái **RECONCILING**, tra cứu payment API bằng idempotency key và escalate có kiểm toán.

### 23.2 Quy trình xử lý FC throttle

1. Xác định state/task nào có **FC.ResourceThrottled**, tần suất và thời điểm.
2. Kiểm tra account/function concurrency limit và FC metrics, requests của workloads khác.
3. Đo **Map MaxConcurrency**, Parallel branches, incoming executions/giây, retries.
4. Thêm backpressure/giảm fan-out, tăng limits có phê duyệt nếu năng lực downstream đủ.
5. Đảm bảo client retry chính sách **bounded exponential backoff**, không tăng toàn bộ FC traffic.
6. Kiểm tra end-to-end latency/failed executions và chi phí sau thay đổi.

### 23.3 Quy trình xử lý WaitForCustomCallback bị kẹt

1. Xem execution state và thời gian đã chờ so với **task timeout**.
2. Xác nhận worker/approval service đã nhận **task token** cho đúng execution.
3. Kiểm tra reviewer/worker auth, token storage, expiry và RAM quyền callback.
4. Tránh gửi raw token qua public webhook; kiểm tra audit của quyết định approval.
5. Nếu đã timeout, **không tự tạo token mới bằng cách gọi lại payment**, cần đánh giá business state và resume/restart plan.
6. Cảnh báo với owner nếu approval quá SLA, có escalation/manual intervention.

## 24. Lab A — StateMachine không gọi dịch vụ ngoài

**Mục tiêu:** tạo một workflow chạy được mà **không cần FC/RDS/OSS**, giúp kiểm tra cú pháp mới, Choice/Parallel/Map và Execution history. Dùng Standard hoặc Express theo nhu cầu quan sát, chỉ trên account lab được duyệt.

### 24.1 Preflight

1. Xác nhận CloudFlow đã được kích hoạt, region hỗ trợ và RAM user có quyền tạo/chạy workflow lab.
2. Tạo **Use Blank Canvas** từ CloudFlow Console, chọn mode phù hợp (ví dụ Standard để xem history và thử Wait).
3. Trong YAML editor, dán mẫu **Type: StateMachine** từ mục 6, không dán FDL lowercase.
4. Xác minh **Workflow Studio diagram** khớp StartAt/Next/End.
5. Đặt name lab có tag/owner để dễ cleanup, không liên kết execution role có quyền mạnh vì chưa gọi cloud APIs.

### 24.2 Chạy các kịch bản

| Thử nghiệm | Input | Kỳ vọng |
| --- | --- | --- |
| Pass-only flow | orderId và requestId bất kỳ | Succeeded, đúng 2 Pass states |
| Choice approved | status=APPROVED | ProcessApproved |
| Choice rejected | status=REJECTED | ProcessRejected |
| Choice unknown | status=UNKNOWN | Fail với InvalidOrderStatus |
| Wait 5 giây | JSON rỗng | State Wait khoảng 5 giây, rồi Succeed |
| Parallel | JSON rỗng | Hai branches đều hoàn thành, output Branch0/Branch1 |
| Distributed Map | Items gồm 4 objects | 4 sub-workflow results, MaxConcurrency không quá 3 |

**Kiểm tra dựa trên execution record**, không chỉ trạng thái biểu tượng màu xanh. Lưu screenshot/JSON output đã che dữ liệu nhạy cảm, error detail và số transitions.

### 24.3 Bài tập thay đổi FDL

1. Đổi StartAt trỏ tới state không tồn tại: xem validation error rồi khôi phục.
2. Bỏ Default của Choice: kiểm tra YAML validation yêu cầu fallback.
3. Cố tình sửa Type thành type ở một state: quan sát parser không nhận ra schema mới.
4. Đặt Wait=400 giây ở Standard: quan sát kiểm tra giới hạn từng Wait (1–300 giây), không chạy thực nếu không cần.
5. Đổi MaxConcurrency từ 3 xuống 1, đo Map duration tương đối khi Processor có thao tác đủ lâu.
6. So cùng workflow với FDL cũ trong tài liệu: liệt kê trường thay đổi **chứ không tự trộn code**.

### 24.4 Kết quả bàn giao

~~~yaml
lab: cloudflow-statemachine-basics
region: ap-southeast-1
mode: Standard
evidence:
  - workflow-definition-validated
  - choice-three-inputs-tested
  - parallel-output-inspected
  - map-execution-history-inspected
checks:
  uses_new_fdl: true
  unexpected_external_apis: 0
  cost_observed_in_billing: true
status: training-only
~~~

Mẫu YAML trên là **phiếu báo cáo lab**, không phải API payload. Kiểm tra số transitions thực và cleanup workflow sau khi lưu evidence.

## 25. Lab B — Workflow gọi Function Compute với Retry và Catch

**Mục tiêu:** thấy Task thực sự invoke FC, phản ứng với lỗi tạm thời và lỗi nghiệp vụ, đồng thời không gọi RDS production.

### 25.1 Chuẩn bị

1. Tạo một FC function **validate-order-lab** nhận JSON với orderId/amount và trả kết quả đơn giản.
2. Ghi contract: amount dương → valid=true; amount âm → lỗi business custom hoặc result invalid, tùy error contract đã chọn.
3. Tạo **CloudFlow execution role** chỉ có quyền **fc:InvokeFunction** đến đúng function/version.
4. Không cần quyền RDS, OSS, payment provider hay EventBridge cho lab này.
5. Chọn **Standard** để quan sát retry/timeout đầy đủ; chạy trên FC/VPC region tương ứng nếu được hỗ trợ.

### 25.2 Hành vi FC giả lập

~~~python
# Mô tả logic FC lab dạng Python minh họa.
# Cách đóng gói handler và event shape phải theo runtime FC thật.
def handler(event, context):
    import json
    data = json.loads(event) if isinstance(event, str) else event
    order_id = data.get("orderId")
    amount = data.get("amount")

    if not order_id:
        raise ValueError("Business.InvalidOrder")
    if amount is None or float(amount) < 0:
        raise ValueError("Business.InvalidOrder")
    if data.get("simulateTransientError"):
        raise RuntimeError("FC demo transient failure")
    return {"valid": True, "orderId": order_id}
~~~

**Đây là pseudocode có thể cần điều chỉnh wrapper/serialization theo FC runtime**. Để Catch thực sự match **Business.InvalidOrder**, phải bảo đảm function SDK/FC trả đúng custom error code, không giả định Python ValueError text tự động thành error type cùng tên. Với transient error, có thể dùng FC failure injection trong môi trường riêng và quan sát **error code thực tế**.

### 25.3 Kiểm thử và đo

| Case | Hành vi mong đợi |
| --- | --- |
| Input hợp lệ | FC gọi một lần, Task succeeded, Flow completed |
| Thiếu orderId | Business rejection, không retry transient 3 lần |
| FC throttled có kiểm soát | Retry theo interval/BackoffRate, sau đó success hoặc Catch |
| FC function version bị gỡ | Authorization/resource error được phân loại |
| Timeout khi FC đã ghi metadata lab | Không áp dụng side effect lần hai nếu Task retry |
| Thay execution role bằng role không có quyền | AccessDenied, không mở AdministratorAccess |

Lưu **ExecutionName, state transitions, retry attempt count, FC invocation logs, response/error code và billed invocations**. Nếu Task logs cho thấy success mà business effect sai, test fail; không được chỉ báo CloudFlow xanh.

### 25.4 Bài tập điều chỉnh

1. Thêm Retry chỉ cho FC.ResourceThrottled và FC.InternalServerError.
2. Catch Business.InvalidOrder tới state Rejected, FnF.ALL tới Failed.
3. Đặt Timeout phù hợp FC max duration và client SLO.
4. Đổi FC alias/version có kiểm soát, thử backward-compatible payload.
5. So chi phí trước/sau khi giảm retry storm.

## 26. Lab C — Callback approval và Saga không thể rollback tự động

**Bối cảnh:** đơn hàng có giá trị trên **5 triệu VND** cần người phụ trách approve trước khi thanh toán. Thời gian duyệt có thể đến **24 giờ**. Bài lab chỉ dùng thanh toán giả.

### 26.1 Thiết kế

~~~mermaid
flowchart TD
  START["Start Standard Execution"] --> CH{"Amount >= approval threshold?"}
  CH -->|No| RES["Reserve test stock"]
  CH -->|Yes| AP["Create approval request + task token"]
  AP --> WAIT["WaitForCustomCallback"]
  WAIT -->|Approved| RES
  WAIT -->|Rejected/Timeout| REJECT["Release any reservation / cancel"]
  RES --> PAY["Simulated payment"]
  PAY -->|Success| OK["COMPLETED"]
  PAY -->|Failure| COMP["Release reservation"]
  COMP --> NO["CANCELLED / MANUAL_REVIEW"]
~~~

### 26.2 Thực hành

1. Dùng **Standard mode**, không Express; xác nhận task callback mode được support cho integration chọn.
2. FC CreateApproval ghi approvalRequestId và task token vào **backend store bảo vệ**, với expiry và reviewer roles.
3. UI cho reviewer đăng nhập; backend xác minh reviewer có quyền của business unit.
4. Reviewer bấm Approve/Reject; backend ghi decision idempotent trước khi gọi **ReportTaskSucceeded** hoặc **ReportTaskFailed**.
5. Nếu reviewer gửi callback hai lần, lần thứ hai không được tạo payment effect mới.
6. Nếu reviewer không phản hồi, timeout policy phải ghi **EXPIRED** và notify owner, không giữ inventory vô hạn.
7. Nếu mock payment đã success nhưng CloudFlow timeout trước response, dùng operationId để truy vấn trạng thái thay vì charge lại.
8. Thử **StopExecution** khi mock external job còn chạy; chứng minh phải cleanup downstream riêng.

### 26.3 Điều kiện PASS

- Approval có **authorized reviewer identity**, timestamp và correlation.
- Task token không xuất hiện trong client response, email, browser URL hoặc SLS logs.
- Rejection không charge payment; timeout không giữ reservation vĩnh viễn.
- Retry/callback duplicates không nhân đôi business effect.
- RDS business state và CloudFlow execution history được đối soát.
- Có runbook/manual review khi callback đến muộn hoặc compensation thất bại.

## 27. Lab D — Workflow media pipeline từ OSS/EventBridge

**Bối cảnh:** một bucket OSS private có 100 ảnh giả, workflow tạo thumbnail và metadata. Không thực hiện OCR dữ liệu cá nhân trong bài.

### 27.1 Sơ đồ

~~~mermaid
flowchart LR
  UP["Upload object to OSS"] --> EVT["EventBridge ObjectCreated"]
  EVT --> CF["CloudFlow Standard Execution"]
  CF --> V["FC validate/checksum"]
  V --> MAP["Map: thumbnail each rendition"]
  MAP --> META["FC write metadata RDS"]
  META --> PUB["EventBridge:PutEvents"]
  PUB --> MON["Projection/search notifications"]
~~~

### 27.2 Bài làm

1. Tạo OSS bucket lab và prefixes **raw/**, **processed/**, **logs/**, chặn truy cập công khai.
2. Cấu hình EventBridge trigger ObjectCreated tới workflow, giới hạn event type/prefix nếu tích hợp hỗ trợ.
3. Tạo FC validate/thumbnail functions chỉ có quyền đọc raw và ghi processed đúng scope.
4. Truyền **bucket + key + object version/checksum + requestId**, không truyền file bytes vào FDL.
5. Dùng Map **MaxConcurrency nhỏ** (ví dụ 3) với tập renditions, benchmark rồi điều chỉnh.
6. Ghi metadata vào RDS bằng idempotent operation key; không tạo 2 rows khi OSS event duplicate.
7. Publish MediaProcessed via EventBridge, kiểm tra **FailedEntryCount** và target retries.
8. Test ảnh hỏng, object bị xóa, FC timeout, Map partial failure và OSS permission denied.
9. Đo duration, billed transitions, FC invocations, OSS requests, SLS logs và số ảnh xử lý đúng.
10. Thu hồi trigger/roles/FC functions/bucket lab theo approval và retention policy.

### 27.3 Tình huống lỗi

| Tình huống | Điều phải làm |
| --- | --- |
| Duplicate ObjectCreated | Dùng object identity + processing version để dedup |
| 1/100 ảnh hỏng | Quarantine, failed-key list; không tuyên bố 100/100 thành công |
| FC hết concurrency | Bounded retry/backpressure/Map concurrency |
| Output file đã tồn tại | Conditional write/version check, không overwrite sai |
| EventBridge publish success nhưng target fail | Theo dõi downstream status/DLQ riêng |
| Workflow stopped khi FC job còn chạy | Đối soát underlying tasks và cleanup |

## 28. Bài tập tình huống và gợi ý giải

### A. API thanh toán cần phản hồi trong 300 ms

Một Spring Boot endpoint dùng CloudFlow để validate input, kiểm tra thông tin đơn và trả eligibility result. Cả hai FC tasks đều chạy nhanh, không có callback.

1. Chọn Standard hay Express?
2. StartExecution hay StartSyncExecution phù hợp API synchronous response?
3. Nếu cả hai FC tổng cộng đôi khi chạy quá 300 ms, ai phải timeout?
4. Client retry POST do timeout có nguy cơ gì?
5. Nên gắn Idempotency-Key và metrics nào?

**Định hướng:** Express/StartSyncExecution đáng PoC cho API nhanh, nhưng phải đo p95/p99 và giới hạn upstream/downstream. Không có retry safety nếu endpoint có non-idempotent writes; dùng idempotency key từ đầu.

### B. Phê duyệt khoản chi phí mất 3 ngày

Người quản lý cần duyệt tạo ECS instance phục vụ batch jobs; workflow chờ nhiều ngày. Đội định dùng Express + Wait 259.200 giây.

1. Vì sao Express không phù hợp?
2. Giới hạn từng Wait state khác max workflow duration thế nào?
3. Hãy mô tả WaitForCustomCallback + reviewer authentication.
4. Callback đến muộn khi request đã hết hạn thì sao?
5. Nếu ECS đã được tạo mà callback bị retry, có nguy cơ duplicate resources không?

**Định hướng:** Standard với custom callback, TTL và auth. Sau approval gọi resource API bằng idempotency/unique tags, kiểm tra resource tồn tại trước khi tạo lại.

### C. Giữ hàng thành công, thanh toán thất bại

Task ReserveInventory commit thành công; CapturePayment trả FC.InternalServerError. CloudFlow Retry 3 lần rồi Catch.

1. Vì sao không thể rollback RDS chỉ bằng Catch?
2. Compensation cần biết reservationId từ đâu?
3. Nếu ReleaseInventory cũng thất bại thì trạng thái nào?
4. Tại sao retry ReserveInventory cần operationId ổn định?
5. Làm sao phân biệt thanh toán chắc chắn thất bại với kết quả ambiguous?

**Định hướng:** compensation ReleaseReservation phải idempotent và được theo dõi; ambiguous payment cần reconciliation, không tự giải phóng hàng hay charge thêm khi chưa xác định.

### D. Map xử lý 50.000 objects khiến FC 429 liên tục

Một đội đặt MaxConcurrency cực lớn để xử lý OSS objects nhanh, nhưng FC account có concurrency nhỏ hơn và RDS metadata writes đã gần 100% CPU.

1. CloudFlow MaxConcurrency có tạo thêm FC capacity không?
2. Cần hạ concurrency và thiết kế backpressure thế nào?
3. Khi một item hỏng, có nên đặt ToleratedFailureCount=50.000 để workflow luôn xanh?
4. Output/result lớn nên để ở đâu?
5. Công thức cost per successfully processed object là gì?

**Định hướng:** Map không làm FC/RDS scale vô hạn; giới hạn fan-out theo bottleneck, lưu object results ở OSS, báo failed IDs và điều phối backfill.

### E. Outbox đã commit nhưng StartExecution lỗi mạng

RDS có order và outbox event. Relay gọi StartExecution nhưng TCP timeout; không biết CloudFlow đã nhận request chưa. Relay thử lại với ExecutionName khác.

1. Vì sao ExecutionName khác có thể tạo duplicate Saga?
2. Dùng deterministic name và DescribeExecution ra sao?
3. Khi same name đã **SUCCEEDED** thì StartExecution trả gì theo docs 10/2026?
4. Business idempotency có được bảo đảm chỉ bằng execution name không?
5. Khi một order có nhiều event versions, naming strategy ra sao?

**Định hướng:** retry với cùng deterministic ExecutionName, tra cứu prior execution và RDS operation ledger; có một bản ghi outbox duy nhất cho logical workflow action.

### F. EventBridge trigger hai lần cho một object

Một OSS ObjectCreated event được gửi lại sau target timeout. CloudFlow chạy hai executions, cùng tạo thumbnail và metadata.

1. EventBridge có hứa business exactly-once không?
2. Payload nào định danh phiên bản object?
3. Nên dedup ở CloudFlow StartExecution hay RDS/OSS write?
4. Có thể dùng checksum + processing config version thế nào?
5. Sau duplicate handling, metrics nào chứng minh state đúng?

**Định hướng:** giữ object key/version/checksum và idempotent FC metadata commit; dedup ở cả trigger và sink, không dựa vào một lớp duy nhất.

### G. Workflow hủy nhưng thanh toán đang chạy

Một người vận hành bấm StopExecution khi Task WaitForSystemCallback báo đang xử lý. CloudFlow báo Stopped nhưng provider payment vẫn tiếp tục.

1. Tại sao dừng orchestration không bằng dừng external job?
2. Khi underlying payment thành công muộn cần làm gì?
3. Có nên start flow mới ngay để refund mà không tra cứu trạng thái?
4. Ai cần quyền manual cancel/compensate và audit?
5. RPO/RTO dữ liệu nguồn và workflow state ảnh hưởng thế nào?

**Định hướng:** StopExecution là best-effort ở integrated tasks; tra cứu payment provider/idempotency status, đưa vào reconciliation/compensation và ghi incident. Không giả định side effects tự rollback.

### H. Cron đối soát chạy hai lần trong cùng business day

EventBridge schedule chạy lúc 02:00 GMT+7, người vận hành còn bấm Run thủ công lúc 02:05 khi lần đầu chưa hoàn tất.

1. CloudFlow làm gì nếu hai execution names khác nhau?
2. Business date lock nên nằm ở đâu?
3. Có nên dùng execution name cố định theo date/job version?
4. Nếu đầu vào là CloudEvents envelope, UserData nằm ở đâu?
5. Nếu hôm đó workflow fail, backfill an toàn ra sao?

**Định hướng:** RDS/table lock/unique runId theo business date, deterministic names, input mapping từ data.UserData và checkpoint output có version. Không để hai runs đồng thời ghi đè cùng Gold partition.

### I. Dự toán workflow 1 triệu executions/tháng

Mỗi execution gồm 1 Choice, 1 Parallel với 2 Tasks, 1 FC Task nối tiếp và 1 Succeed. Đội muốn ước tính step transitions và phí nhưng không có số liệu retries.

1. Trước hết tính số transitions happy path theo kiểu state thực chạy.
2. Tại sao không tính các nhánh Choice không được chọn?
3. Map/Retry có thể làm số thực khác gì?
4. Ngoài CloudFlow charges, phải thêm các phí nào?
5. Nên đo cost per attempted execution hay successful business outcome?

**Định hướng:** Happy path gồm **Choice(1) + Parallel(1) + 2 branch Tasks(2) + FC Task(1) + Succeed(1) = 6 transitions/execution**, nếu không có các states khác. Với 1 triệu lần là **6 triệu transitions trước retries/changes**, và TCO còn phụ thuộc downstream.

## 29. Những ngộ nhận cần tránh

| Ngộ nhận | Điều đúng hơn |
| --- | --- |
| “CloudFlow là message queue.” | CloudFlow điều phối trạng thái các Task; MQ lưu/phân phối messages và có delivery semantics riêng |
| “CloudFlow có transaction phân tán tự động giữa mọi API.” | Cần Saga compensation, idempotency và canonical DB |
| “Standard mode luôn chạy state đúng một lần.” | Docs công bố **at-least-once**, Task có thể chạy lại |
| “Express phù hợp chờ approval vài ngày.” | Express tối đa 5 phút và chỉ hỗ trợ RequestComplete |
| “Wait mỗi state có thể chờ một năm.” | Wait có giới hạn riêng 1–300s Standard và 1–20s Express |
| “Cú pháp type: flow và Type: StateMachine trộn được.” | FDL cũ và Spec mới khác cấu trúc/biến và mapping |
| “Choice không cần Default.” | FDL mới yêu cầu Default khi không Branch nào khớp |
| “Parallel bảo đảm các nhánh hoàn tất theo thứ tự khai báo.” | Nhánh chạy đồng thời và hoàn tất độc lập |
| “Map MaxConcurrency làm FC/RDS tự tăng vô hạn.” | Chỉ tăng fan-out, cần downstream quotas và backpressure |
| “Map SUCCEEDED nghĩa 100% items đúng.” | Nếu cho phép tolerated failures thì phải đối soát failed items |
| “RequestComplete + Async FC nghĩa job xong.” | Có thể chỉ chờ API accepted, không chờ business completion |
| “Mọi API CloudFlow đều hỗ trợ callback.” | WaitForSystemCallback phụ thuộc từng integration |
| “StopExecution sẽ hủy tất cả external side effects.” | Cancel có thể best-effort, external jobs vẫn chạy |
| “Catch tự rollback RDS hoặc refund tiền.” | Catch chỉ đổi nhánh workflow; compensation là logic ứng dụng |
| “Retries không ảnh hưởng correctness.” | Retry non-idempotent payment có thể double charge |
| “FnF.ALL nên retry vô hạn mọi Task.” | Phải phân loại transient/business/ambiguous errors |
| “EventBridge PutEvents success = webhook ERP đã thành công.” | Chỉ nghĩa event đã được EventBridge nhận, downstream xử lý riêng |
| “ExecutionName unique đủ thay idempotent DB.” | Chỉ hạn chế execution duplicates; không bảo vệ side effects ở Task |
| “Flow created thành công nghĩa FC có quyền truy cập RDS.” | CloudFlow execution role khác FC runtime role và DB credentials |
| “CloudFlow nhận private IP RDS trực tiếp trong mọi Task.” | Network path phụ thuộc integration; dùng FC trong VPC khi cần |
| “Lịch CloudFlow là cron chạy theo giờ máy ở Việt Nam.” | TimeZone/EventBridge schedule phải đặt/kiểm tra rõ |
| “Workflow history là nguồn dữ liệu kế toán.” | RDS/ledger canonical và audit là nguồn giao dịch |
| “Không có execution đang chạy thì hoàn toàn không có phí.” | CloudFlow charge theo transitions, còn FC/OSS/SLS/EventBridge resources có chi phí riêng |
| “Chỉ tối ưu ít bước nhất là tốt nhất.” | Tối ưu theo business correctness, latency, recovery và total cost |

## 30. Checklist trước khi vận hành CloudFlow production

**Thiết kế luồng**

- [ ] Đã xác định use case, business invariants, SLO latency, RTO/RPO và workflow owner.
- [ ] Đã chọn **Standard/Express** theo duration/callback/throughput/history, không chọn theo tên gọi.
- [ ] Đã dùng FDL **StateMachine SpecVersion v1**, không trộn lowercase FDL cũ.
- [ ] Mỗi state có StartAt/Next/End hợp lệ, Choice có Default và tất cả branches có exit rõ.
- [ ] Workflow definition, FC aliases, resource ARNs và change tickets được version-control.
- [ ] Input/output schema, JSONPath/constructors và context boundaries được kiểm tra.
- [ ] Payload lớn truyền qua OSS URI + version/checksum, không nhét secrets/PII vào execution history.
- [ ] Parallel branches thực sự độc lập hoặc có compensation cho partial effects.
- [ ] Map MaxConcurrency/tolerated failures/failed item reconciliation được định nghĩa.
- [ ] External Task integration chọn **RequestComplete/SystemCallback/CustomCallback** đúng semantics.

**Bảo đảm nghiệp vụ**

- [ ] RDS/DB canonical có operation ledger, unique requestId và aggregate version guard.
- [ ] Có transactional outbox hoặc thiết kế tương đương khi commit DB + start workflow.
- [ ] ExecutionName deterministic cho cùng logical workflow action khi StartExecution retry.
- [ ] FC/HTTP Tasks có **idempotency key** ổn định qua mọi retry.
- [ ] Retry chỉ áp cho lỗi phù hợp, timeout/backoff và downstream rate limit được cân đối.
- [ ] Timeout ambiguous của payment/shipment có reconciliation trước khi lặp thao tác.
- [ ] Các forward steps có compensation conditions/status/owner rõ ràng.
- [ ] Compensation cũng idempotent và có **MANUAL_REVIEW** khi thất bại.
- [ ] EventBridge/OSS/MQ duplicate delivery được xử lý, không tạo lại business effects.
- [ ] StopExecution/late callback không tự bypass business state machine.

**Security và integrations**

- [ ] CloudFlow operator chỉ có quyền tạo/execute/describe/stop flows cần thiết.
- [ ] CloudFlow execution role có quyền **invoke đúng FC/APIs/bus**, trust principal chính xác.
- [ ] FC runtime role có quyền RDS/OSS/Secrets Manager theo nhiệm vụ, không dùng AdministratorAccess.
- [ ] VPC routing, TLS, HTTP endpoint allowlist và callback token security đã được kiểm tra.
- [ ] Không có AccessKey/password/payment token/task token trong YAML definition, input, output hoặc logs.
- [ ] EventBridge schedule và HTTP trigger có auth/IP restrictions/rule quotas phù hợp.
- [ ] Cross-region data residency, egress, permissions và compliance đã được duyệt.
- [ ] Audit logs cho role/flow/schedule changes có retention/owner.

**Vận hành và chi phí**

- [ ] Có alerts về failed/timeout executions, stuck callbacks, retry storms và FC throttle.
- [ ] Có metrics business: pending outbox, uncompensated reservations, ambiguous payments, late approvals.
- [ ] GetExecutionHistory/FC logs/traceId được dùng để truy vết từng logical request.
- [ ] Có retry/replay/failback runbook, không reset execution hoặc outbox mù quáng.
- [ ] Đã test duplicate/crash/timeout/partial success/callback race/role denied/downstream 429.
- [ ] Có concurrency budgets cho Express/Standard/Map, FC, RDS và external APIs.
- [ ] Đã dự toán step transitions + FC/RDS/OSS/EventBridge/SLS/API Gateway/network charges.
- [ ] Có CI validation của FDL, staging execution tests, immutable/pinned release strategy.
- [ ] Có quy trình DR/cross-region flow version + canonical DB recovery + old-writer fencing.
- [ ] Đã gắn tags/resource groups/owner/budget alerts; lab workflows/schedules được cleanup đúng quy trình.

## 31. Tài liệu Alibaba Cloud chính thức

Các nguồn dưới đây được kiểm tra theo tài liệu công bố đến **29/11/2026**. Khi triển khai, đọc **đúng phiên bản FDL mới**, kiểm tra quotas/regions/SDK/edition và giá trên Console; nhiều đường dẫn tài liệu CloudFlow vẫn chứa slug **serverless-workflow** vì tên sản phẩm cũ.

### Tổng quan, modes và FDL

- [CloudFlow – What is CloudFlow](https://www.alibabacloud.com/help/en/serverless-workflow/latest/what-is-cloudflow) — orchestrator/steps/retries/checkpoint.
- [CloudFlow – Standard and Express modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/standard-workflow-and-express-workflow) — duration, concurrency, callback, at-least-once.
- [FDL StateMachine overview](https://www.alibabacloud.com/help/en/serverless-workflow/latest/process-definition-introduction) — Type/SpecVersion/StartAt/States, scopes và state types.
- [Old/new CloudFlow compatibility](https://www.alibabacloud.com/help/en/serverless-workflow/latest/differences-and-compatibility-between-old-and-new-versions-of-serverless) — syntax mapping, conversion và SDK compatibility.
- [Workflow Studio interface](https://www.alibabacloud.com/help/en/serverless-workflow/latest/interface-overview) — actions/flow nodes, visual canvas/YAML.
- [Create workflow from blank canvas](https://www.alibabacloud.com/help/en/serverless-workflow/latest/create-workflow) — create, configure, role và run.

### State types, data passing và errors

- [Choice state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/select-choice) — Branches/Condition/Default.
- [Parallel state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/parallel) — branches, output shape, branch limit.
- [Distributed Map mode](https://www.alibabacloud.com/help/en/serverless-workflow/latest/distributed-mode) — Processor/ProcessorConfig, ItemsPath, OSS ItemReader, MaxConcurrency.
- [Wait state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/wait-wait) — pause duration Standard/Express.
- [Data passing](https://www.alibabacloud.com/help/en/serverless-workflow/latest/data-transfer) — $Input/$Context, constructors và state propagation.
- [Inputs and outputs](https://www.alibabacloud.com/help/en/serverless-workflow/latest/inputs-and-outputs) — data mapping và hạn chế payload đời cũ; lưu ý syntax version.
- [Task state](https://www.alibabacloud.com/help/en/serverless-workflow/latest/task-task) — FC, cloud OpenAPI, HTTP, parameters, TaskMode, timeout.
- [Error handling – Retry/Catch](https://www.alibabacloud.com/help/en/serverless-workflow/latest/error-handling) — FnF/FC errors, BackoffRate, Catch OutputConstructor.
- [Service integration modes](https://www.alibabacloud.com/help/en/serverless-workflow/latest/service-integration-pattern) — RequestComplete, system/custom callback và cancellation limits.
- [Integrate CloudFlow with FC](https://help.aliyun.com/en/document_detail/2400200.html) — FC:InvokeFunction, function ARN và invocation modes.
- [Integrate CloudFlow with EventBridge](https://www.alibabacloud.com/help/en/serverless-workflow/latest/integrated-event-bus-eventbridge) — EventBridge:PutEvents và downstream acknowledgement boundary.

### Execution API, scheduling và bảo mật

- [Execute and inspect workflows](https://www.alibabacloud.com/help/en/serverless-workflow/latest/execution-process) — Console, StartExecution/StartSyncExecution/DescribeExecution.
- [StartExecution API reference](https://www.alibabacloud.com/help/en/serverless-workflow/latest/api-fnf-2019-03-15-startexecution) — Standard-only semantics và ExecutionName duplicates.
- [Make CloudFlow API requests](https://www.alibabacloud.com/help/en/serverless-workflow/latest/call-method) — HTTPS RPC, endpoints và signature.
- [Execution role](https://www.alibabacloud.com/help/en/serverless-workflow/latest/create-exxcution-fole) — RAM role trust và least privilege policies.
- [Workflow scheduling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/introduction-to-workflow-scheduling) — event-driven và scheduled triggers.
- [Time-based scheduling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/timing-scheduling) — EventBridge cron/timezone/UserData.
- [EventBridge event scheduling](https://www.alibabacloud.com/help/en/serverless-workflow/latest/eventbridge-event-scheduling) — OSS/MQ/SLS/HTTP events và rule quotas.
- [Schedule workflows using Terraform](https://www.alibabacloud.com/help/en/serverless-workflow/latest/use-terraform-to-operate-cloudflow-scheduled-scheduling) — EventBridge resources/IaC.
- [CloudFlow billing overview](https://www.alibabacloud.com/help/en/serverless-workflow/latest/billing-billing) — step transitions và mức phí tham khảo 2026.
