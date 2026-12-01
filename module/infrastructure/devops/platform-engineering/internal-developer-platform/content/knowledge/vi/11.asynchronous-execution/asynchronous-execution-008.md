# Xử lý thành công một phần và thao tác bù giữa nhiều hệ thống

Một thao tác tự phục vụ trong Internal Developer Platform (IDP) thường chạm đến nhiều hệ thống độc lập. Khi tạo một dịch vụ mới, nền tảng có thể tạo repository trong Git provider, cấp danh tính workload, đăng ký service catalog, cấp môi trường cloud, tạo pipeline CI/CD và cấu hình quan sát. Mỗi hệ thống có API, trạng thái, thời gian phản hồi và cơ chế lỗi riêng. Vì vậy, không thể giả định toàn bộ quy trình sẽ thành công hoặc thất bại cùng một lúc.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi một số bước đã thành công nhưng bước khác thất bại, workflow cần biểu diễn đúng phần việc đã hoàn tất, quyết định tiếp tục khắc phục hay bù trừ các thay đổi đã thực hiện, và theo dõi đến khi đạt trạng thái cuối có thể giải thích. Bài viết trình bày cách thiết kế quy trình này bằng mô hình Saga, compensation, trạng thái bền vững, idempotency, reconciliation và các quy tắc vận hành.

## 1. Vì sao workflow nhiều hệ thống có thể chỉ thành công một phần?

Trong một transaction cơ sở dữ liệu, hệ thống có thể dùng cơ chế commit hoặc rollback để giữ tính nguyên tử trong phạm vi transaction đó. Nhưng một workflow IDP thường gọi nhiều hệ thống qua mạng: Git provider, identity provider, cloud API, secrets manager, CI/CD và service catalog. Các hệ thống này không cùng chia sẻ một transaction coordinator và không thể rollback đồng bộ chỉ bằng một lệnh.

Ví dụ, workflow tạo dịch vụ có các bước:

1. Tạo repository từ template.
2. Gán nhóm sở hữu và quyền truy cập.
3. Tạo workload identity.
4. Cấp namespace và tài nguyên runtime.
5. Tạo secrets reference và policy truy cập.
6. Tạo pipeline build/deploy.
7. Đăng ký endpoint, owner và liên kết vận hành vào service catalog.

Giả sử repository, quyền và workload identity đã được tạo; namespace cũng đã cấp thành công. Khi tạo pipeline, CI/CD provider trả lỗi. Lúc này hệ thống đang ở trạng thái thành công một phần: một số side effect đã xảy ra ở hệ thống bên ngoài, trong khi mục tiêu tổng thể chưa đạt.

Các nguyên nhân phổ biến gồm:

- Provider tạm thời không khả dụng hoặc giới hạn tốc độ request.
- Timeout xảy ra sau khi hệ thống đích đã thực hiện thay đổi nhưng trước khi client nhận response.
- Quyền hoặc policy thay đổi trong lúc workflow đang chạy.
- Một bước phụ thuộc vào tài nguyên chưa sẵn sàng.
- Dữ liệu đầu vào không tương thích với hệ thống tiếp theo.
- Worker bị restart hoặc mất lease sau khi gửi lệnh nhưng trước khi lưu kết quả.
- Người dùng hủy yêu cầu khi một số bước đã hoàn tất.

Nếu chỉ đánh dấu workflow là `failed`, người dùng không biết những tài nguyên nào vẫn tồn tại. Nếu chạy lại toàn bộ từ đầu, hệ thống có thể tạo trùng. Nếu xóa tất cả ngay lập tức, có thể xóa nhầm tài nguyên đã được người dùng tiếp quản hoặc không thể phục hồi dữ liệu. Vì vậy, partial success cần được mô hình hóa như một trạng thái có chủ đích, có lịch sử và có quy trình xử lý.

## 2. Phân biệt trạng thái tổng thể và trạng thái từng bước

Một operation tổng thể có thể chưa hoàn tất trong khi một số step đã thành công. Không nên nén toàn bộ kết quả thành một boolean `success` hoặc `failed`.

### 2.1. Trạng thái operation

Một mô hình tham khảo:

| Trạng thái | Ý nghĩa |
|---|---|
| `accepted` | Yêu cầu đã được tiếp nhận và có operation ID |
| `running` | Workflow đang thực hiện các bước |
| `waiting` | Đang chờ phê duyệt, đầu vào hoặc dependency |
| `partially_succeeded` | Một số bước hoặc tài nguyên đã thành công, nhưng mục tiêu tổng thể chưa hoàn tất |
| `recovering` | Workflow đang tiếp tục tiến về mục tiêu ban đầu sau lỗi |
| `compensating` | Workflow đang thực hiện các hành động bù cho side effect đã xảy ra |
| `manual_intervention_required` | Không thể tự tiếp tục hoặc bù trừ an toàn; cần người có trách nhiệm xử lý |
| `succeeded` | Tất cả điều kiện hoàn tất của operation đã được xác minh |
| `failed` | Operation kết thúc không thành công theo chính sách, không còn hành động tự động đang chạy |
| `cancelled` | Yêu cầu đã được hủy và quy trình hủy đạt điều kiện kết thúc đã định nghĩa |

`partially_succeeded` không nhất thiết là trạng thái kết thúc. Operation có thể chuyển sang `recovering`, `compensating` hoặc `manual_intervention_required`. Chỉ khi các điều kiện kết thúc đã rõ, hệ thống mới nên đánh dấu operation là terminal.

### 2.2. Trạng thái từng step

Mỗi step cần có trạng thái riêng, chẳng hạn:

| Trạng thái step | Ý nghĩa |
|---|---|
| `not_started` | Chưa bắt đầu thực hiện |
| `running` | Đang gọi hệ thống đích hoặc xử lý nội bộ |
| `succeeded` | Side effect đã được xác nhận và kết quả được lưu |
| `failed` | Step thất bại với kết quả đã xác định |
| `unknown` | Chưa xác định hệ thống đích đã thực hiện side effect hay chưa |
| `skipped` | Không cần chạy theo nhánh workflow hoặc policy |
| `compensation_pending` | Cần chạy hành động bù |
| `compensating` | Hành động bù đang thực hiện |
| `compensated` | Hành động bù đã hoàn tất theo tiêu chí xác minh |
| `compensation_failed` | Hành động bù thất bại hoặc cần can thiệp |

Trạng thái `unknown` rất quan trọng. Ví dụ, cloud API đã nhận lệnh tạo namespace nhưng response bị timeout. Workflow không thể kết luận namespace chưa tồn tại. Trước khi retry hoặc compensation, cần truy vấn provider bằng request ID, resource ID, idempotency token hoặc metadata ownership.

### 2.3. Trạng thái tài nguyên là một chiều riêng

Operation có thể đã thất bại nhưng tài nguyên vẫn ở trạng thái `active`, `provisioning` hoặc `orphaned`. Ngược lại, operation có thể `succeeded` nhưng một tài nguyên sau đó trở thành `degraded`. Do đó cần phân biệt:

- Operation state: quy trình điều phối đã đi đến đâu.
- Step state: từng hành động đã xảy ra như thế nào.
- Resource state: tài nguyên thực tế đang tồn tại và hoạt động ra sao.

Giao diện IDP nên hiển thị cả kết quả operation và những resource còn tồn tại khi điều đó ảnh hưởng đến quyết định của người dùng.

## 3. Mô hình hóa workflow như một Saga

Saga là mẫu thiết kế cho một quy trình dài gồm nhiều transaction cục bộ. Mỗi bước có hành động thực hiện (forward action) và, nếu có thể, một hành động bù (compensating action). Khi một bước không thể tiếp tục, workflow có thể thực hiện các hành động bù để giảm hoặc đảo ngược tác động của những bước trước.

Saga không tạo ra một transaction nguyên tử xuyên qua nhiều hệ thống. Trong suốt quá trình, các hệ thống có thể quan sát được trạng thái trung gian. Compensation cũng không bảo đảm khôi phục chính xác trạng thái ban đầu; nó thực hiện một hành động mới nhằm xử lý hậu quả của hành động trước.

### 3.1. Định nghĩa forward action và compensation

Ví dụ cho quy trình bootstrap một dịch vụ:

| Thứ tự | Forward action | Kết quả cần lưu | Compensation có thể có |
|---|---|---|---|
| 1 | Tạo repository | Repository ID, URL, template version | Archive hoặc xóa nếu chưa được tiếp quản |
| 2 | Gán team permission | Permission ID hoặc change record | Thu hồi đúng quyền do operation vừa cấp |
| 3 | Tạo workload identity | Identity ID và trust policy reference | Thu hồi identity nếu chưa được workload sử dụng |
| 4 | Tạo namespace | Namespace ID và cluster reference | Xóa namespace sau khi xác minh không còn workload/dữ liệu cần giữ |
| 5 | Tạo secret reference | Secret ID/version và policy reference | Thu hồi secret version hoặc binding do operation tạo |
| 6 | Tạo pipeline | Pipeline ID và webhook ID | Disable/xóa pipeline và webhook nếu chưa được sử dụng |
| 7 | Đăng ký catalog | Entity ID và relationship IDs | Đánh dấu abandoned hoặc gỡ entity theo chính sách |

Không phải mọi forward action đều có compensation hoàn hảo. Gửi email, phát hành thông báo hoặc tạo audit event không thể xóa sự kiện đã xảy ra. Với các hành động đó, compensation có thể là gửi thông báo đính chính hoặc ghi sự kiện bổ sung.

### 3.2. Sơ đồ Saga orchestration

```mermaid
flowchart TD
    A[Accept project request] --> B[Create repository]
    B --> C[Assign permissions]
    C --> D[Create workload identity]
    D --> E[Provision namespace]
    E --> F[Create pipeline]
    F --> G[Register service catalog]
    G --> H[Verify all capabilities]
    H --> I[Operation succeeded]
    F -->|Failure| J[Mark partial success]
    J --> K{Recovery policy}
    K -->|Retry/forward recovery| L[Retry failed step]
    L --> F
    K -->|Abort and compensate| M[Compensate completed steps]
    M --> N[Verify residual resources]
    N --> O{Cleanup complete?}
    O -->|Yes| P[Cancelled or failed with cleanup complete]
    O -->|No| Q[Manual intervention required]
```

Sơ đồ minh họa một Saga được điều phối tập trung (orchestration). Một coordinator lưu trạng thái, quyết định step tiếp theo và khởi chạy compensation. Với quy trình đơn giản, có thể dùng event choreography; lựa chọn phụ thuộc độ phức tạp, khả năng quan sát và yêu cầu kiểm soát.

### 3.3. Compensation là hành động mới, không phải xóa lịch sử

Nếu bước tạo repository thành công rồi bước tạo pipeline thất bại, việc archive repository là một sự kiện mới. Lịch sử phải giữ cả hai: repository đã được tạo và sau đó được archive. Không nên sửa event cũ thành “repository chưa từng được tạo”. Audit trail cần phản ánh những gì thực sự xảy ra.

## 4. Chọn forward recovery hay backward recovery

Khi một step thất bại, hệ thống thường có hai hướng xử lý chính:

- **Forward recovery:** khắc phục nguyên nhân và tiếp tục hoàn thành mục tiêu ban đầu.
- **Backward recovery bằng compensation:** thực hiện hành động bù cho những thay đổi đã xảy ra để đưa quy trình đến một trạng thái kết thúc an toàn.

Không có một lựa chọn đúng cho mọi tình huống. Quyết định phụ thuộc loại lỗi, tính lặp an toàn, giá trị của tài nguyên đã tạo, khả năng tiếp tục và chính sách sản phẩm.

### 4.1. Khi nên tiếp tục theo hướng forward recovery

Forward recovery phù hợp khi:

- Lỗi có khả năng tạm thời và có thể retry an toàn.
- Các bước đã hoàn tất vẫn hữu ích cho mục tiêu ban đầu.
- Không có policy hoặc dữ liệu đầu vào sai cần hủy toàn bộ.
- Provider hỗ trợ truy vấn trạng thái và idempotency.
- Việc compensation có rủi ro hoặc chi phí lớn hơn tiếp tục.

Ví dụ, CI/CD provider trả `503` khi tạo pipeline nhưng repository, identity và namespace đều hợp lệ. Workflow có thể retry bước tạo pipeline theo backoff thay vì xóa toàn bộ dự án.

### 4.2. Khi nên compensation

Compensation phù hợp khi:

- Người dùng hủy yêu cầu và chính sách cho phép dọn các tài nguyên đã tạo.
- Một lỗi không thể phục hồi khiến mục tiêu không còn khả thi.
- Policy bị vi phạm và tài nguyên không được phép tiếp tục tồn tại.
- Các tài nguyên đã tạo không còn giá trị độc lập hoặc có thể gây chi phí/rủi ro.
- Có compensation an toàn, đã được định nghĩa và kiểm tra.

Ví dụ, request khai báo sai data classification khiến database được cấp ở vùng không phù hợp. Sau khi xác minh resource ownership, workflow cần dừng bước mới, xử lý dữ liệu theo chính sách và bù trừ tài nguyên đã cấp.

### 4.3. Khi cần quyết định thủ công

Chuyển sang manual intervention khi:

- Kết quả provider không thể xác định sau reconciliation.
- Tài nguyên đã được người dùng tiếp quản hoặc có dữ liệu mới.
- Compensation có thể gây mất dữ liệu hoặc gián đoạn dịch vụ.
- Ownership hoặc quyền xóa không rõ ràng.
- Hành động bù đã thất bại nhiều lần hoặc provider không hỗ trợ.
- Có nghĩa vụ pháp lý, retention hoặc phê duyệt đặc biệt.

Không nên tiếp tục retry hoặc xóa tự động chỉ để workflow sớm đạt trạng thái terminal. Một trạng thái chờ xử lý có owner và thông tin đầy đủ an toàn hơn một kết quả “thành công” giả.

### 4.4. Bảng quyết định minh họa

| Tình huống | Hướng xử lý thường phù hợp | Điều cần xác minh |
|---|---|---|
| HTTP 429/503 từ provider | Forward recovery với backoff | Retry limit, provider guidance, idempotency |
| Validation hoặc policy rejection | Dừng bước mới; sửa request hoặc compensation | Tài nguyên nào đã tạo trước khi policy thay đổi? |
| Timeout sau khi gửi lệnh tạo | Reconcile rồi mới quyết định | Resource có tồn tại không? |
| Người dùng hủy khi chưa có side effect | Hủy operation | Có step nào đã bắt đầu ở provider không? |
| Người dùng hủy sau khi tạo một phần | Compensation theo policy hoặc giữ lại phần đã tạo | Ownership, dữ liệu, dependency và confirmation |
| Provider không hỗ trợ delete | Giữ lại, archive hoặc manual handling | Ai nhận trách nhiệm và chi phí còn lại là gì? |

## 5. Thiết kế dependency graph và thứ tự bù trừ

Các step của Saga có thể phụ thuộc nhau hoặc chạy song song. Compensation phải tôn trọng những phụ thuộc đó.

### 5.1. Biểu diễn dependency graph

Ví dụ, workload chỉ có thể deploy sau khi identity, network và namespace sẵn sàng:

```mermaid
flowchart TD
    A[Validate request] --> B[Create repository]
    A --> C[Create network binding]
    C --> D[Create namespace]
    A --> E[Create workload identity]
    B --> F[Create CI pipeline]
    D --> G[Deploy workload]
    E --> G
    F --> G
    G --> H[Register operational metadata]
```

Các nhánh độc lập như tạo repository và tạo network binding có thể chạy song song nếu policy và capacity cho phép. Nếu một nhánh thất bại, workflow cần xác định các nhánh còn lại có tiếp tục hay dừng.

### 5.2. Compensation theo thứ tự ngược dependency

Thông thường, cần gỡ những thành phần phụ thuộc trước khi gỡ thành phần nền tảng. Nếu workload dùng namespace, phải dừng hoặc gỡ workload trước khi xóa namespace. Nếu pipeline dùng repository, phải disable webhook hoặc pipeline trước khi archive repository.

Với dependency graph có nhánh song song, không thể chỉ đảo ngược danh sách step theo thứ tự bắt đầu. Cần tính thứ tự bù dựa trên đồ thị phụ thuộc và trạng thái thực tế của từng nhánh.

### 5.3. Compensation độc lập và compensation bị chặn

Một số hành động bù có thể chạy song song nếu không phụ thuộc nhau. Ví dụ, thu hồi quyền Git và xóa một catalog draft có thể độc lập. Nhưng không nên xóa namespace khi còn workload đang chạy trong đó.

Mỗi compensation cần khai báo:

- Những step hoặc resource nào phải được xử lý trước.
- Điều kiện bắt đầu và điều kiện hoàn tất.
- Điều kiện an toàn để bỏ qua (đã được xử lý trước đó).
- Lỗi nào có thể retry và lỗi nào cần người xử lý.
- Resource ID và ownership cần kiểm tra.

## 6. Lưu trạng thái bền vững và kết quả từng step

Coordinator không thể chỉ dựa vào bộ nhớ của worker. Nếu process bị restart sau khi provider đã tạo tài nguyên, worker mới cần biết side effect đó đã xảy ra để tránh tạo trùng hoặc bỏ sót compensation.

### 6.1. Operation record

Operation record có thể lưu:

| Trường | Mục đích |
|---|---|
| `operationId` | Định danh ổn định của Saga |
| `requestId` | Liên kết với yêu cầu sản phẩm ban đầu |
| `state` | Trạng thái tổng thể |
| `workflowVersion` | Phiên bản định nghĩa workflow |
| `requestSnapshot` | Dữ liệu đầu vào đã chuẩn hóa, không chứa secret thô |
| `startedAt`, `updatedAt`, `completedAt` | Mốc thời gian xử lý |
| `owner` | Actor/team chịu trách nhiệm |
| `policyVersion` | Phiên bản policy được áp dụng |
| `correlationId` | Liên kết log, trace và event |
| `nextAction` | Hành động hoặc điều kiện tiếp theo |

### 6.2. Step execution record

Mỗi step cần ghi nhận ít nhất:

- Step ID và tên capability.
- Trạng thái forward action.
- Attempt number và thời điểm thử.
- Idempotency key hoặc provider request reference.
- Resource ID/provider operation ID nếu đã biết.
- Output đã chuẩn hóa và an toàn.
- Error code và phân loại retryability.
- Compensation action, trạng thái và kết quả.
- Quan hệ phụ thuộc.

### 6.3. Không cập nhật state trước khi có bằng chứng

Không nên đánh dấu `succeeded` ngay khi gửi request đến provider. Cần có bằng chứng phù hợp, chẳng hạn response xác nhận, truy vấn trạng thái hoặc quan sát resource tồn tại đúng cấu hình.

Ngược lại, nếu request timeout, không được đánh dấu `failed` theo nghĩa chắc chắn chưa có side effect. Hãy dùng `unknown` và reconcile. Đây là ranh giới quan trọng để tránh tạo trùng hoặc compensation nhầm.

### 6.4. Lưu event và state một cách nhất quán

Nếu operation state được lưu trong database nhưng event được gửi đến message broker riêng, có thể xảy ra trường hợp state đã commit nhưng event không được publish hoặc ngược lại. Transactional outbox là một cách giải quyết: ghi state change và outbox event trong cùng transaction cục bộ, sau đó publisher gửi event và đánh dấu đã phát.

Consumer nên hỗ trợ deduplication vì event có thể được giao nhiều lần. Event cần có event ID, operation ID và sequence hoặc version để xử lý thứ tự và phát hiện sự kiện cũ.

## 7. Idempotency và xử lý kết quả không xác định

Một workflow nhiều hệ thống thường có retry ở cả tầng client, coordinator và provider. Nếu không có idempotency, một lần retry có thể tạo side effect thứ hai.

### 7.1. Idempotency ở request tổng thể

Client gửi idempotency key khi tạo operation. Backend ràng buộc key với actor, loại yêu cầu và payload đã chuẩn hóa. Gửi lại cùng key và cùng payload nên trả về operation hiện có; cùng key nhưng payload khác phải bị từ chối.

### 7.2. Idempotency ở từng step

Idempotency key của operation không tự động bảo đảm các provider call là idempotent. Mỗi step nên có key ổn định dựa trên operation ID và step ID, hoặc external request reference mà provider hỗ trợ.

Ví dụ:

```text
operation_id = op-82c1
step_id      = provision_namespace
idempotency  = op-82c1:provision_namespace
```

Nếu worker retry, provider hoặc adapter có thể nhận diện cùng ý định. Nếu provider không hỗ trợ idempotency key, adapter cần truy vấn resource theo ownership label hoặc deterministic name trước khi tạo mới.

### 7.3. Xử lý trạng thái unknown

Khi một provider call timeout:

1. Ghi step state là `unknown`.
2. Lưu request reference, idempotency key và thời điểm gửi.
3. Truy vấn provider bằng external operation ID hoặc resource metadata.
4. Nếu resource đã tồn tại và khớp ownership, cập nhật step thành `succeeded`.
5. Nếu provider xác nhận chưa tạo, retry theo policy.
6. Nếu không thể xác định, giữ `unknown` và chuyển xử lý theo timeout/escalation policy.

Không được coi việc không tìm thấy resource ngay lập tức là bằng chứng chắc chắn chưa tạo nếu provider có độ trễ eventual consistency. Có thể cần backoff và nhiều lần truy vấn trước khi kết luận.

### 7.4. Phân biệt retry forward và retry compensation

Forward retry thử lại bước tạo hoặc cập nhật để đạt mục tiêu ban đầu. Compensation retry thử lại hành động bù để xử lý side effect đã xảy ra. Hai loại retry cần queue, metrics, error policy và giới hạn riêng; không dùng cùng một trạng thái mơ hồ như `retrying` mà không biết đang retry hướng nào.

## 8. Thiết kế compensation an toàn

Compensation có thể gây thay đổi hoặc xóa dữ liệu. Nó cần được xem là một thao tác có quyền, có policy và có audit riêng.

### 8.1. Compensation phải dựa trên resource identity

Không xóa tài nguyên chỉ dựa trên tên hiển thị. Trước khi bù trừ, xác minh:

- Resource ID có khớp với output đã lưu của step không?
- Resource có metadata `managed-by`, `operation-id` và `project-id` phù hợp không?
- Resource có được tạo bởi operation này hay tồn tại trước đó?
- Owner có thay đổi hoặc resource đã được tiếp quản không?
- Resource có consumer, dữ liệu hoặc dependency mới không?
- Policy retention, backup hoặc legal hold có ngăn hành động không?

Nếu thông tin ownership không khớp, compensation phải dừng và chuyển người có trách nhiệm xem xét.

### 8.2. Compensation cần điều kiện trước và sau

Ví dụ với hành động thu hồi permission:

- Precondition: permission được tạo bởi operation hiện tại và chưa được một policy khác yêu cầu giữ.
- Action: thu hồi đúng binding đã tạo.
- Postcondition: binding không còn tồn tại; quyền hợp lệ khác vẫn được giữ.
- Idempotency: nếu binding đã được thu hồi, coi compensation đã đạt trạng thái mong muốn sau khi xác minh.

Với database, postcondition có thể cần xác minh tài nguyên đã được xóa hoặc chuyển sang trạng thái archive theo policy. Nếu database có dữ liệu mới, không được tự động xóa chỉ vì operation bootstrap thất bại.

### 8.3. Compensation có thể là forward action

Một số trường hợp, hành động bù không xóa tài nguyên mà tạo ra một trạng thái mới an toàn hơn. Ví dụ:

- Thu hồi quyền ghi nhưng giữ quyền đọc để điều tra.
- Scale workload về 0 thay vì xóa deployment.
- Archive repository thay vì hard delete.
- Đánh dấu catalog entity là `abandoned` thay vì xóa lịch sử.
- Tạo một thông báo đính chính thay vì xóa thông báo đã gửi.

Điều này nhắc lại rằng compensation không đồng nghĩa rollback tuyệt đối. Nó nhằm đưa hệ thống đến trạng thái được chấp nhận theo policy và nghiệp vụ.

### 8.4. Không compensation mù quáng những bước đã được tiếp quản

Một operation có thể chạy trong vài phút; người dùng có thể mở repository, thêm commit hoặc kết nối một consumer trước khi bước sau thất bại. Trước khi archive hoặc xóa repository, workflow cần kiểm tra điều kiện tiếp quản. Có thể giữ lại tài nguyên và tạo task cho owner quyết định.

## 9. Xử lý lỗi compensation và manual intervention

Compensation cũng có thể thất bại. Provider có thể không khả dụng, quyền xóa đã bị thu hồi hoặc dependency chưa được dọn. Không được giả định rằng khi bắt đầu compensation thì workflow chắc chắn kết thúc sạch.

### 9.1. Trạng thái của compensation

| Trạng thái | Ý nghĩa |
|---|---|
| `pending` | Đang chờ đến lượt bù trừ |
| `running` | Compensation đang thực hiện |
| `succeeded` | Hành động bù đã đạt postcondition |
| `skipped` | Không cần bù hoặc tài nguyên được giữ lại theo quyết định có ghi nhận |
| `retryable_failed` | Thất bại tạm thời, có thể retry |
| `blocked` | Bị chặn bởi dependency, policy, ownership hoặc dữ liệu |
| `permanent_failed` | Không thể tự xử lý tiếp theo policy hiện tại |

Operation tổng thể chỉ nên kết thúc là `cancelled` hoặc `failed` khi mọi compensation bắt buộc đã đạt trạng thái được chấp nhận. Nếu còn tài nguyên cần xử lý, giữ trạng thái như `compensation_pending` hoặc `manual_intervention_required`.

### 9.2. Cleanup queue và retry policy riêng

Compensation có thể được đưa vào durable queue để worker khác tiếp tục sau restart. Mỗi task cần operation ID, step ID, resource ID, action, attempt, deadline và owner. Dùng exponential backoff với jitter cho lỗi tạm thời; giới hạn số lần thử và chuyển sang dead-letter/manual queue khi vượt ngưỡng.

Không nên xóa task khỏi queue chỉ vì hết retry. Cần giữ lại trạng thái, error code, lịch sử và người nhận xử lý. Các tài nguyên còn tồn tại cần được theo dõi chi phí và mức độ rủi ro.

### 9.3. Manual intervention có hợp đồng rõ

Khi cần con người, cung cấp:

- Điều gì đã thành công và điều gì thất bại.
- Những resource còn tồn tại cùng ID và provider.
- Compensation nào đã chạy và kết quả.
- Vì sao tự động xử lý bị chặn.
- Người hoặc nhóm owner chịu trách nhiệm.
- Runbook và hành động được phép.
- Điều kiện để tiếp tục, hoàn tất compensation hoặc chấp nhận giữ lại tài nguyên.

Sau thao tác thủ công, người vận hành cần ghi nhận kết quả vào operation record để workflow không tiếp tục thực hiện một compensation đã hoàn tất hoặc không còn phù hợp.

## 10. Consistency và khả năng quan sát trạng thái trung gian

Saga cho phép các hệ thống có trạng thái trung gian trong một khoảng thời gian. Điều đó có nghĩa consistency thường là eventual consistency ở cấp quy trình, không phải atomic consistency xuyên tất cả provider.

### 10.1. Xác định invariant cần được giữ

Invariant là điều kiện không được vi phạm, kể cả trong thời gian workflow đang chạy. Ví dụ:

- Workload không được nhận quyền truy cập production nếu approval chưa hợp lệ.
- Resource có dữ liệu nhạy cảm không được cấp ở region bị cấm.
- Một service không được đánh dấu `ready` khi dependency bắt buộc chưa sẵn sàng.
- Tài nguyên được tạo phải có owner và operation reference để truy vết.
- Không được xóa resource khi ownership chưa được xác minh.

Những invariant này cần được bảo vệ ở đúng ranh giới, chẳng hạn policy engine, provider adapter hoặc bước kiểm tra trước deploy. Không nên chỉ dựa vào giao diện để giữ invariant.

### 10.2. Phân biệt trạng thái tạm thời và trạng thái được công bố

Một namespace có thể đã tồn tại nhưng project chưa sẵn sàng cho developer sử dụng. Catalog có thể đăng ký entity ở trạng thái `provisioning` hoặc `pending_validation`, sau đó chuyển sang `active` khi các điều kiện cần thiết hoàn tất.

Nếu người dùng thấy một tài nguyên ở trạng thái một phần, giao diện cần giải thích nó đã được tạo nhưng chưa được hỗ trợ đầy đủ hoặc chưa sẵn sàng sử dụng. Tránh công bố endpoint hoặc secret reference trước khi quyền và policy được xác minh.

### 10.3. Eventual consistency và truy vấn provider

Một số provider cần thời gian để resource xuất hiện trong API đọc sau khi tạo. Reconciliation cần tính đến độ trễ này, không kết luận thất bại ngay khi truy vấn đầu tiên chưa thấy resource. Có thể dùng trạng thái `pending_visibility`, retry có giới hạn và deadline phù hợp.

### 10.4. Outbox, inbox và event deduplication

Khi Saga giao tiếp qua message broker, producer có thể publish lại event nếu không nhận được acknowledgement. Consumer có thể nhận cùng event nhiều lần. Thiết kế nên có:

- Outbox record được ghi cùng transaction state cục bộ.
- Event ID ổn định để deduplicate.
- Inbox hoặc processed-event record ở consumer.
- Operation/step version hoặc sequence để bỏ qua event cũ.
- Idempotent handler và cập nhật state có điều kiện.

Không giả định broker cung cấp exactly-once end-to-end cho side effect ở provider. Hãy thiết kế theo khả năng giao ít nhất một lần (at-least-once) và làm cho handler an toàn khi nhận lặp.

## 11. Orchestration và choreography

Hai cách tổ chức Saga phổ biến là orchestration và choreography. Chúng khác nhau ở nơi lưu quyết định và điều phối bước tiếp theo.

| Khía cạnh | Orchestration | Choreography |
|---|---|---|
| Điều phối | Một coordinator quyết định bước tiếp theo | Các service phản ứng với event của nhau |
| Trạng thái tổng thể | Thường có operation state tập trung | Có thể phân tán, cần correlation và projection |
| Luồng xử lý | Dễ nhìn toàn bộ flow trong workflow definition | Flow được hình thành từ quan hệ event giữa service |
| Compensation | Coordinator có thể lập kế hoạch bù theo lịch sử | Các service phát event và thực hiện compensation theo hợp đồng |
| Phù hợp | Workflow nhiều bước, cần approval, timeout và kiểm soát rõ | Quy trình event-driven tương đối độc lập, ít điều phối tập trung |
| Rủi ro | Coordinator có thể thành điểm phức tạp hoặc phụ thuộc trung tâm | Khó theo dõi luồng tổng thể và phát hiện vòng lặp event |

Với quy trình tạo dự án của IDP, orchestration thường dễ quan sát vì cần phối hợp Git, identity, cloud, CI/CD và catalog theo một operation. Choreography có thể phù hợp cho những phản ứng hậu kỳ độc lập, ví dụ phát event resource-created để hệ thống billing và observability cập nhật dữ liệu.

Không nên chọn choreography chỉ để tránh một coordinator, cũng không nên dùng orchestration cho mọi event nhỏ. Có thể kết hợp: coordinator quản lý quy trình provisioning chính; event-driven consumers cập nhật các hệ thống phụ trợ.

## 12. Ví dụ end-to-end: tạo môi trường dịch vụ qua nhiều provider

Giả sử developer gửi yêu cầu tạo môi trường development cho `orders-api`. Workflow cần tạo repository, workload identity, namespace, database, pipeline và catalog metadata.

### 12.1. Forward execution

| Step | Provider | Kết quả |
|---|---|---|
| `create_repo` | Git provider | Thành công, `repo-204` |
| `create_identity` | Identity provider | Thành công, `identity-88` |
| `create_namespace` | Kubernetes/cloud | Thành công, `ns-orders-dev` |
| `create_database` | Database service | Thành công, `db-731` |
| `create_pipeline` | CI/CD provider | Timeout, kết quả chưa rõ |
| `register_catalog` | Service catalog | Chưa bắt đầu |

Operation chuyển sang `partially_succeeded`. Workflow không được tự kết luận pipeline chưa tồn tại vì timeout có thể xảy ra sau khi provider đã tạo pipeline.

### 12.2. Reconcile kết quả không rõ

Coordinator truy vấn CI/CD provider bằng idempotency key hoặc external request reference. Nếu pipeline đã tồn tại, nó lưu pipeline ID và đánh dấu step `succeeded`. Nếu provider xác nhận chưa tạo, coordinator có thể retry. Nếu không thể xác định sau deadline, operation chuyển sang `manual_intervention_required` hoặc tiếp tục reconcile theo policy.

### 12.3. Quyết định forward recovery

Giả sử provider xác nhận pipeline chưa được tạo và lỗi là tạm thời. Workflow retry `create_pipeline` bằng cùng step identity. Pipeline được tạo thành công; sau đó catalog entity được đăng ký và operation chuyển `succeeded` khi các kiểm tra cần thiết hoàn tất.

Không cần compensation repository, identity, namespace hay database vì chúng vẫn phục vụ mục tiêu ban đầu và không có policy yêu cầu hủy.

### 12.4. Trường hợp người dùng hủy trước khi retry

Nếu người dùng hủy khi operation đang partial success, policy cần xác định có giữ repository hay xóa toàn bộ. Coordinator dừng step mới, xác minh pipeline chưa tồn tại, sau đó chạy compensation theo dependency:

1. Xóa database nếu chưa có dữ liệu cần giữ và policy cho phép.
2. Xóa namespace sau khi xác minh không còn workload hoặc resource phụ thuộc.
3. Thu hồi workload identity và trust binding.
4. Gỡ quyền được cấp trong operation.
5. Archive repository nếu chưa được tiếp quản; nếu có commit hoặc owner đã bắt đầu sử dụng, chuyển owner quyết định.
6. Ghi catalog entity là abandoned hoặc gỡ theo policy.

Các compensation có thể chạy song song nếu độc lập. Nếu xóa database thất bại, workflow cần ghi lại resource còn tồn tại và tạo cleanup task; không đánh dấu `cancelled` sạch khi điều kiện cleanup bắt buộc chưa đạt.

### 12.5. Trạng thái cuối có thể có

| Kết quả | Trạng thái operation | Thông tin cần hiển thị |
|---|---|---|
| Tất cả step hoàn tất | `succeeded` | Project, resources, endpoint và hướng dẫn tiếp theo |
| Forward recovery thành công | `succeeded` | Lịch sử lần lỗi, retry và kết quả cuối |
| Compensation hoàn tất | `cancelled` hoặc `failed` theo nguyên nhân | Những resource đã dọn và những resource được giữ lại |
| Một compensation còn lỗi | `manual_intervention_required` hoặc `compensation_pending` | Resource còn tồn tại, owner, lỗi và runbook |
| Provider outcome chưa rõ | `manual_intervention_required` hoặc `recovering` | Provider reference và hành động reconcile tiếp theo |

## 13. Thiết kế API và event contract

API nên phản ánh operation state, step state và resource state riêng biệt. Client không nên phải suy ra partial success từ nhiều thông báo lỗi rời rạc.

### 13.1. Tạo operation bất đồng bộ

```http
POST /api/v1/project-provisioning
Idempotency-Key: 4a3b1f9e-6d2a-4f31-a7c2-9e4a1d5f2b30
Content-Type: application/json
```

```json
{
  "serviceId": "orders-api",
  "ownerTeam": "team-order-platform",
  "environment": "development",
  "capabilities": [
    "git.repository",
    "identity.workload",
    "compute.namespace",
    "data.postgresql",
    "delivery.pipeline"
  ]
}
```

Server có thể trả `202 Accepted` cùng operation ID. `202` chỉ xác nhận request được tiếp nhận để xử lý, không có nghĩa toàn bộ tài nguyên đã sẵn sàng.

### 13.2. Truy vấn operation và step outcomes

```http
GET /api/v1/operations/op-82c1
```

```json
{
  "operationId": "op-82c1",
  "state": "partially_succeeded",
  "recoveryMode": "forward_recovery",
  "steps": [
    {"id": "create_repo", "state": "succeeded", "resourceId": "repo-204"},
    {"id": "create_identity", "state": "succeeded", "resourceId": "identity-88"},
    {"id": "create_namespace", "state": "succeeded", "resourceId": "ns-orders-dev"},
    {"id": "create_database", "state": "succeeded", "resourceId": "db-731"},
    {"id": "create_pipeline", "state": "unknown", "providerRequestId": "ci-req-992"},
    {"id": "register_catalog", "state": "not_started"}
  ],
  "nextAction": "RECONCILE_PROVIDER_OUTCOME",
  "updatedAt": "2026-12-01T10:15:00+07:00"
}
```

API có thể cung cấp resource references và compensation status ở endpoint chi tiết riêng. Chỉ trả trường mà actor được phép xem; không đưa secret value hoặc nội dung policy nhạy cảm vào response.

### 13.3. Event contract

Event có thể có cấu trúc:

```json
{
  "eventId": "evt-00821",
  "eventType": "step.compensation.started",
  "operationId": "op-82c1",
  "stepId": "create_namespace",
  "sequence": 18,
  "occurredAt": "2026-12-01T10:18:00+07:00",
  "actor": "workflow-coordinator",
  "resource": {
    "kind": "namespace",
    "id": "ns-orders-dev"
  },
  "reasonCode": "USER_CANCELLED"
}
```

Event contract nên version hóa. Consumer phải xử lý event trùng, event đến muộn và event không đúng thứ tự. `eventId` hỗ trợ deduplication; `sequence` hoặc operation version hỗ trợ kiểm tra thứ tự; `correlationId` liên kết log và trace.

### 13.4. Hành động của client

Client có thể gửi `cancel`, `retry` hoặc `resume` nếu API công bố hành động đó trong trạng thái hiện tại. Tuy nhiên, server vẫn phải kiểm tra state, quyền và precondition tại thời điểm thực thi. Không dựa vào nút giao diện để bảo đảm tính hợp lệ.

## 14. Bảo mật, quyền và audit trong compensation

Compensation có thể thu hồi quyền, xóa tài nguyên hoặc thay đổi cấu hình. Vì vậy, nó cần cùng mức kiểm soát như forward action, thậm chí chặt hơn với thao tác phá hủy.

- Dùng workload identity riêng cho coordinator và giới hạn quyền theo provider/resource scope.
- Không dùng credential người dùng để worker chạy nền sau khi phiên đăng nhập kết thúc.
- Kiểm tra operation ownership và resource ownership trước mỗi compensation.
- Phân biệt quyền yêu cầu hủy, quyền phê duyệt và quyền thực hiện cleanup.
- Với resource có dữ liệu hoặc criticality cao, yêu cầu approval hoặc manual confirmation theo policy.
- Ghi actor, reason, policy version, resource ID, action, result và timestamp.
- Không ghi secret, token hoặc dữ liệu nhạy cảm vào event/log.
- Bảo vệ operation record, event history và compensation queue khỏi sửa trái phép.

Nếu một tài nguyên đã được chuyển giao cho team khác, coordinator không nên dùng quyền hệ thống để xóa chỉ vì resource được tạo trong operation ban đầu. Ownership hiện tại và policy decommission phải được kiểm tra.

## 15. Kiểm thử Saga và các tình huống partial success

Kiểm thử chỉ happy path không đủ cho workflow nhiều hệ thống. Cần kiểm tra lỗi ở từng ranh giới và xác minh cả kết quả forward lẫn compensation.

### 15.1. Failure injection

Một bộ tình huống hữu ích:

- Provider trả lỗi trước khi tạo tài nguyên.
- Provider tạo tài nguyên nhưng response timeout.
- Worker crash sau provider success nhưng trước khi lưu step result.
- Worker restart trong lúc compensation đang chạy.
- Hai event giống nhau được giao đến consumer.
- Event đến sai thứ tự hoặc đến muộn sau khi operation đã đổi trạng thái.
- Một compensation thất bại trong khi các compensation độc lập khác thành công.
- Resource đã được người dùng thay đổi hoặc tiếp quản trước khi bù trừ.
- Policy hoặc quyền thay đổi giữa forward action và compensation.
- Provider eventual consistency khiến resource chưa xuất hiện ngay trong truy vấn.

### 15.2. Invariant cần kiểm tra

- Không tạo duplicate resource khi retry cùng operation/step.
- Không đánh dấu step `succeeded` khi chưa có bằng chứng.
- Không coi timeout là chắc chắn chưa tạo side effect.
- Không chạy compensation cho resource không thuộc operation hoặc đã chuyển owner.
- Không xóa resource khi dependency hoặc retention policy chưa được đáp ứng.
- Không đánh dấu operation terminal khi compensation bắt buộc còn pending.
- Mọi resource còn tồn tại đều có ID, owner và hành động tiếp theo.
- Event history phản ánh đầy đủ forward action và compensation.

### 15.3. Kiểm thử contract và mô phỏng provider

Adapter provider có thể được kiểm thử với mock hoặc sandbox để mô phỏng timeout, rate limit, eventual consistency và response không xác định. Tuy nhiên, cần có integration test định kỳ với provider thật ở môi trường phù hợp để phát hiện khác biệt về semantics, permission và API behavior.

## 16. Quan sát và đo lường chất lượng xử lý partial success

Một workflow có thể có tỷ lệ tạo thành công cao nhưng vẫn để lại nhiều tài nguyên mồ côi hoặc compensation tồn đọng. Vì vậy, cần đo cả forward path và recovery path.

| Chỉ số | Ý nghĩa |
|---|---|
| Partial success rate | Tỷ lệ operation có ít nhất một step thành công và một step chưa hoàn tất/thất bại |
| Forward recovery rate | Tỷ lệ partial operation được tiếp tục thành công mà không cần compensation |
| Compensation success rate | Tỷ lệ compensation đạt postcondition |
| Compensation duration | Thời gian từ quyết định bù đến khi xử lý xong |
| Unknown outcome count | Số step có kết quả provider chưa xác định |
| Manual intervention rate | Tỷ lệ operation cần người vận hành can thiệp |
| Orphan resource count | Số resource không còn liên kết hợp lệ với operation/project |
| Duplicate side-effect rate | Tỷ lệ tạo trùng do retry hoặc event lặp |
| Residual cost | Chi phí tài nguyên còn tồn tại sau operation thất bại/hủy |
| Compensation retry count | Số lần thử bù trừ theo provider và loại resource |

Nên phân tích theo template version, provider, capability, môi trường và criticality. Khi partial success tăng ở một provider cụ thể, có thể cần xem lại adapter, timeout, idempotency hoặc quota. Khi compensation duration tăng, có thể queue hoặc quyền cleanup đang là điểm nghẽn.

## 17. Những sai lầm thường gặp

- **Xem workflow nhiều hệ thống như một transaction nguyên tử:** không có rollback đồng bộ giữa các provider. Hãy mô hình hóa từng step và side effect.
- **Chỉ lưu trạng thái tổng thể:** không biết tài nguyên nào đã tạo hoặc cần bù. Hãy lưu step execution record.
- **Coi timeout là thất bại chắc chắn:** provider có thể đã thực hiện side effect. Hãy dùng trạng thái `unknown` và reconciliation.
- **Retry toàn bộ workflow:** có thể tạo trùng hoặc lặp tác động. Hãy retry từ step an toàn dựa trên checkpoint.
- **Cho rằng compensation luôn hoàn tác hoàn hảo:** một số side effect không thể đảo ngược. Hãy định nghĩa postcondition và trạng thái giữ lại.
- **Bù trừ theo thứ tự danh sách:** có thể xóa dependency trước consumer. Hãy dùng dependency graph.
- **Không kiểm tra ownership:** có thể xóa tài nguyên đã được tiếp quản hoặc thuộc hệ thống khác.
- **Đánh dấu cancelled khi cleanup còn lỗi:** che giấu tài nguyên và chi phí còn tồn tại. Hãy giữ trạng thái pending/manual.
- **Không tách forward retry và compensation retry:** khó hiểu operation đang tiến đến mục tiêu hay đang dọn hậu quả.
- **Bỏ qua event trùng và event sai thứ tự:** state có thể lùi hoặc compensation chạy lặp. Hãy dùng event ID, sequence và conditional update.
- **Không giữ lịch sử sau compensation:** khó điều tra và kiểm toán. Compensation phải được ghi như một sự kiện mới.

## 18. Checklist thiết kế xử lý partial success và compensation

Trước khi phát hành workflow điều phối nhiều hệ thống, hãy xác nhận:

- [ ] Operation state, step state và resource state được mô hình hóa riêng.
- [ ] Mỗi step có forward action, output, side effect và điều kiện hoàn tất.
- [ ] Kết quả `unknown` được xử lý riêng với `not_started` và `failed`.
- [ ] Dependency graph thể hiện được nhánh song song và thứ tự phụ thuộc.
- [ ] Mỗi side effect có compensation hoặc lý do rõ vì sao không thể bù tự động.
- [ ] Quy tắc chọn forward recovery, compensation hoặc manual intervention được định nghĩa.
- [ ] Compensation có precondition, postcondition, ownership check và idempotency.
- [ ] Trạng thái và checkpoint được lưu bền vững trước khi worker tiếp tục step tiếp theo.
- [ ] Request, provider call và event có định danh để deduplicate.
- [ ] Retry forward và retry compensation có policy, deadline và metrics riêng.
- [ ] Event history ghi cả forward action lẫn compensation, không sửa lịch sử cũ.
- [ ] Reconciliation xử lý provider timeout và eventual consistency.
- [ ] Cleanup queue có retry, dead-letter handling, owner và escalation.
- [ ] Operation không terminal khi compensation bắt buộc còn pending hoặc blocked.
- [ ] API và giao diện cho biết phần đã thành công, resource còn tồn tại và hành động tiếp theo.
- [ ] Quyền cleanup, approval, audit và retention được kiểm tra.
- [ ] Có failure injection cho worker crash, provider timeout, duplicate event và compensation failure.
- [ ] Có metrics cho partial success, recovery, compensation, orphan resource và residual cost.

Xử lý thành công một phần và thao tác bù là năng lực cốt lõi của một IDP điều phối nhiều hệ thống. Khi workflow lưu được trạng thái từng bước, phân biệt rõ kết quả chưa xác định, lựa chọn có căn cứ giữa forward recovery và compensation, và theo dõi mọi tài nguyên còn lại, nền tảng có thể phục hồi an toàn sau lỗi. Người dùng nhận được kết quả minh bạch; đội vận hành có đủ bằng chứng để xử lý ngoại lệ; tổ chức tránh được tài nguyên trùng, quyền dư thừa và trạng thái không nhất quán kéo dài.
