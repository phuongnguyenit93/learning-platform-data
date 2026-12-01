# Nền tảng tập hợp nhiều liên kết nhưng người dùng vẫn phải tự phối hợp mọi bước

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) được thiết kế như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một sai lầm thường gặp khi xây IDP là tập hợp các liên kết tới source control, CI/CD, cloud console, registry, secret manager, observability và tài liệu vào một portal rồi xem đó là self-service platform.

Portal tập hợp liên kết có thể giúp người dùng tìm công cụ nhanh hơn, nhưng không tự động kết nối quy trình giữa các công cụ. Developer vẫn phải biết thứ tự thao tác, tự sao chép dữ liệu, tự xin quyền, tự theo dõi trạng thái ở nhiều nơi, tự xử lý lỗi và tự xác định ai chịu trách nhiệm khi một bước thất bại. Các hệ thống phía sau vẫn hoạt động như những silo độc lập; portal chỉ đặt chúng cạnh nhau.

Một IDP có giá trị cần giúp developer hoàn thành một công việc đầu cuối. Nền tảng phải điều phối những bước cần thiết, chuyển ngữ cảnh giữa các hệ thống, quản lý trạng thái, áp dụng policy, xử lý lỗi và cung cấp một điểm quan sát nhất quán. Không phải mọi thao tác đều cần được tự động hóa, nhưng những bước lặp lại và có contract rõ nên được kết nối thành workflow có thể theo dõi.

Bài này phân tích anti-pattern “link hub”, những sự cố thường phát sinh khi người dùng vẫn phải tự phối hợp, và cách chuyển từ một portal điều hướng sang một sản phẩm self-service thực sự. Trọng tâm là developer journey, orchestration, ownership, state management, observability, recovery và đo lường kết quả.

## 1. Nhận diện anti-pattern link hub

Một portal dễ bị biến thành link hub khi nó hiển thị các nút hoặc card như:

- Tạo repository trong source control.
- Mở trang pipeline của CI/CD.
- Mở cloud console để cấp resource.
- Truy cập registry để tìm image.
- Mở secret manager để tạo credential.
- Truy cập Kubernetes dashboard để deploy.
- Mở observability tool để tìm dashboard.
- Mở wiki để đọc hướng dẫn.
- Mở ticketing system để xin approval.

Những liên kết này có thể hữu ích như điểm truy cập, nhưng nếu người dùng vẫn phải tự thực hiện từng bước và tự giữ thông tin giữa chúng, nền tảng chưa giải quyết được công việc đầu cuối.

Dấu hiệu nhận biết:

- Người dùng phải mở nhiều tab và chuyển qua lại giữa các hệ thống.
- Cùng một thông tin như service name, owner, environment phải nhập nhiều lần.
- Không có operation ID chung để liên kết các bước.
- Portal không biết repository đã tạo hay pipeline đã cấu hình.
- Người dùng phải tự kiểm tra bước trước đã hoàn tất chưa.
- Một bước thất bại nhưng không có hướng dẫn tiếp tục từ trạng thái hiện tại.
- Người dùng phải hỏi nhiều team để biết bước tiếp theo.
- Dashboard chỉ đếm lượt click hoặc lượt mở link, không đo công việc đã hoàn thành.

Link hub có thể là bước khởi đầu để khám phá công cụ, nhưng không nên được xem là bằng chứng IDP đã cung cấp self-service.

## 2. Phân biệt portal điều hướng và platform product

Một portal điều hướng giúp tìm nơi thực hiện công việc. Một platform product cung cấp contract, workflow và trạng thái để người dùng hoàn thành công việc qua một hành trình được hỗ trợ.

| Khía cạnh | Link hub | Self-service platform |
|---|---|---|
| Mục tiêu | Tìm đúng công cụ | Hoàn thành công việc |
| Luồng xử lý | Người dùng tự nối các bước | Workflow điều phối bước cần thiết |
| Dữ liệu | Nhập lại ở từng hệ thống | Metadata được truyền qua contract |
| Trạng thái | Xem riêng ở từng công cụ | Operation state thống nhất |
| Lỗi | Người dùng tự tìm nguyên nhân | Lỗi có ngữ cảnh và hướng khắc phục |
| Quyền | Xin quyền từng nơi | Policy và identity được tích hợp |
| Ownership | Người dùng tự tìm nhóm phụ trách | Service catalog và escalation rõ |
| Audit | Log rời rạc | Correlation giữa request, action và kết quả |
| Đo lường | Page view và click | Completion, lead time, success và effort |
| Hỗ trợ | Wiki và liên kết | Golden path, runbook và support path |

Điểm khác biệt cốt lõi nằm ở trách nhiệm đối với hành trình. Nền tảng không nhất thiết phải thay thế các công cụ chuyên dụng; nó cần kết nối chúng thành năng lực nhất quán và giúp developer không phải tự quản lý những chi tiết phối hợp lặp lại.

## 3. Vì sao link hub thường xuất hiện?

Anti-pattern này thường xuất phát từ những quyết định hợp lý ở phạm vi nhỏ nhưng không được tiến hóa thành product capability.

### Bắt đầu từ danh mục công cụ

Đội nền tảng có thể bắt đầu bằng việc liệt kê các công cụ hiện có rồi xây trang portal. Cách làm này cải thiện discovery nhưng không xuất phát từ developer journey.

### Ownership bị chia cắt

Mỗi hệ thống có một owner và quy trình riêng. Portal team có thể không có API hoặc quyền để kết nối các hệ thống đó. Vì vậy, họ chỉ liên kết tới giao diện hiện hữu.

### Thiếu API và contract

Nếu công cụ chỉ hỗ trợ thao tác thủ công hoặc API không ổn định, platform team khó tự động hóa. Người dùng tiếp tục thao tác qua UI.

### Tự động hóa theo từng bước rời rạc

Có thể đã có script tạo repository hoặc workflow provision resource, nhưng các bước không được kết nối thành một operation có trạng thái và recovery.

### Đo sai thành công

Số lượng link, lượt click hoặc số công cụ tích hợp được dùng làm chỉ số tiến độ. Các chỉ số này không chứng minh developer hoàn thành công việc nhanh hơn.

### Sợ tạo thêm một hệ thống trung tâm

Một số tổ chức tránh orchestration vì lo platform trở thành điểm lỗi hoặc phải sở hữu quá nhiều logic. Kết quả là người dùng phải làm phần orchestration thủ công. Cách giải quyết là thiết kế workflow có boundary, owner và failure isolation rõ ràng thay vì bỏ trống trách nhiệm điều phối.

## 4. Chi phí phối hợp bị đẩy sang developer

Khi các công cụ chỉ được đặt cạnh nhau, developer phải tự làm công việc tích hợp:

- Nhớ thứ tự thao tác.
- Sao chép identifier và cấu hình.
- Kiểm tra quyền ở từng hệ thống.
- Theo dõi trạng thái ở nhiều giao diện.
- Tìm tài liệu phù hợp với version hiện tại.
- Xử lý lỗi và xác định bước nào đã hoàn tất.
- Giữ danh sách resource đã tạo để cleanup.
- Liên hệ nhiều nhóm khi có vấn đề.

Đây là coordination tax. Nó làm tăng thời gian chờ, khả năng nhập sai dữ liệu và chi phí chuyển ngữ cảnh. Một thao tác kỹ thuật chỉ mất vài phút có thể kéo dài nhiều ngày do ticket, approval, thiếu thông tin hoặc không rõ owner.

Chi phí này thường không xuất hiện trong dashboard của từng công cụ. CI/CD có thể báo pipeline thành công, cloud console báo resource đã tạo, còn developer vẫn chưa deploy được vì thiếu secret hoặc DNS. Mỗi hệ thống có thể khỏe trong khi toàn bộ journey thất bại.

## 5. Vẽ developer journey trước khi chọn link hoặc tích hợp

Để tránh xây portal từ danh sách công cụ, hãy bắt đầu bằng công việc mà developer cần hoàn thành.

Ví dụ journey “tạo một service mới và deploy lần đầu”:

1. Khám phá template được hỗ trợ.
2. Chọn runtime và nhập metadata.
3. Xác thực owner và quyền tạo service.
4. Tạo repository và cấu hình branch protection.
5. Sinh project từ template.
6. Tạo pipeline và quyền truy cập registry.
7. Cấp namespace hoặc environment.
8. Cấu hình workload identity và secret reference.
9. Build và publish artifact.
10. Deploy service.
11. Kiểm tra health và telemetry.
12. Đăng ký service, owner, dashboard và runbook trong catalog.

Với từng bước, ghi rõ input, output, hệ thống tham gia, owner, thời gian chờ, điều kiện hoàn tất và lỗi thường gặp. Sau đó xác định bước nào có thể tự động hóa, bước nào cần approval và bước nào phải do developer quyết định.

Một journey map có thể cho thấy portal chỉ cần điều hướng ở một số bước, nhưng cần orchestration ở những bước có dependency và trạng thái liên quan.

## 6. Phân biệt discovery, action và orchestration

Ba loại khả năng này bổ trợ nhau:

- **Discovery:** giúp người dùng tìm service, template, capability, tài liệu và owner.
- **Action:** cho phép thực hiện một thao tác có contract, ví dụ tạo repository hoặc yêu cầu môi trường.
- **Orchestration:** kết nối nhiều action thành workflow có trạng thái, retry, dependency và recovery.

Link hub chủ yếu cung cấp discovery. Một portal có form gọi một API duy nhất đã cung cấp action. IDP thực sự giải quyết journey khi những action liên quan được orchestration thành một kết quả đầu cuối.

Không phải mọi link cần được thay bằng workflow. Link tới tài liệu tham khảo hoặc công cụ chuyên dụng có thể vẫn phù hợp. Cần ưu tiên những journey lặp lại, có nhiều handoff, dễ sai và có kết quả kiểm tra được.

## 7. Chọn workflow đầu tiên để thay thế phối hợp thủ công

Không nên bắt đầu bằng việc tích hợp mọi hệ thống. Chọn một workflow có giá trị cao và scope có thể kiểm soát.

Tiêu chí lựa chọn:

- Nhiều developer thực hiện lặp lại.
- Có thời gian chờ hoặc nhiều lần handoff.
- Các bước và kết quả có thể mô tả rõ.
- Có API hoặc cơ chế automation được hỗ trợ.
- Có owner ở từng dependency.
- Có thể chạy trong môi trường an toàn.
- Có thể đo baseline và kết quả.
- Có thể xử lý lỗi mà không tạo side effect trùng.

Ví dụ, workflow bootstrap service thường phù hợp vì có kết quả cụ thể: repository, pipeline, environment và catalog entry sẵn sàng. Nhưng nếu tổ chức chưa có API quản lý source control hoặc chưa có cách provision identity an toàn, nên thu hẹp phạm vi và giải quyết dependency trước.

## 8. Thiết kế một workflow đầu cuối

Workflow nên được định nghĩa theo các bước và contract thay vì chuỗi click UI.

Ví dụ workflow bootstrap service:

~~~mermaid
flowchart TD
    A[Developer submits service request] --> B[Validate identity, owner and policy]
    B --> C[Create operation record]
    C --> D[Create repository]
    D --> E[Generate project from template]
    E --> F[Configure pipeline and registry]
    F --> G[Provision development environment]
    G --> H[Configure workload identity and secrets]
    H --> I[Build and deploy]
    I --> J[Verify health and register catalog]
    J --> K[Return service URL, dashboard and runbook]
~~~

Mỗi bước cần có:

- Input được kiểm tra theo schema.
- Output có identifier ổn định.
- Timeout và retry policy.
- Idempotency hoặc cách reconciliation.
- Owner và dependency.
- Log, metric và trace.
- Điều kiện thành công và thất bại.
- Cách tiếp tục, bù trừ hoặc hủy.

Workflow không nên phụ thuộc vào việc người dùng phải biết các bước nội bộ. Portal có thể trình bày tiến độ đơn giản, trong khi hệ thống orchestration giữ state chi tiết.

## 9. Quản lý operation state thống nhất

Khi nhiều hệ thống tham gia, người dùng cần một trạng thái tổng thể cho request. Ví dụ:

| Trạng thái | Ý nghĩa |
|---|---|
| Submitted | Người dùng gửi yêu cầu |
| Validating | Kiểm tra dữ liệu, identity và policy |
| Queued | Đang chờ worker hoặc quota |
| Running | Các bước workflow đang thực thi |
| WaitingApproval | Đang chờ người có quyền phê duyệt |
| WaitingDependency | Một dependency tạm thời chưa sẵn sàng |
| PartiallyCompleted | Một số bước đã xong, còn bước khác chưa |
| ReconciliationRequired | Chưa xác định chắc chắn side effect của provider |
| Succeeded | Kết quả đầu cuối đã được xác minh |
| Failed | Không thể tiếp tục theo policy |
| Cancelled | Đã hủy theo semantics được hỗ trợ |

Không nên hiển thị “Success” chỉ vì repository đã được tạo nếu pipeline hoặc environment vẫn chưa sẵn sàng. Trạng thái tổng thể cần dựa trên postcondition của journey.

Khi một bước thất bại, người dùng cần biết bước nào hoàn tất, bước nào đang chờ, bước nào thất bại và có thể tiếp tục từ đâu.

## 10. Tránh trạng thái rời rạc giữa nhiều công cụ

Nếu mỗi hệ thống có một status riêng, portal cần ánh xạ chúng vào operation model chung mà không làm mất chi tiết.

Ví dụ:

- Source control trả repository created.
- CI/CD trả pipeline pending.
- Cloud provider trả environment provisioning.
- Secret manager trả credential version active.
- Deployment controller trả rollout progressing.

Workflow engine lưu state chuyển đổi và correlation giữa các resource. Portal hiển thị tiến độ tổng thể, đồng thời cho phép xem chi tiết từng bước theo quyền.

Không nên chỉ lưu một chuỗi status cuối cùng. Cần giữ event/history để điều tra và xác định bước nào gây lỗi. Mapping status phải có version hoặc được kiểm thử khi provider thay đổi semantics.

## 11. Duy trì context xuyên suốt journey

Một nguyên nhân lớn khiến người dùng phải phối hợp thủ công là dữ liệu không được truyền giữa công cụ.

Context chung có thể gồm:

- Service ID và tên.
- Owner team và contact.
- Environment và region.
- Repository và source revision.
- Template ID/version.
- Runtime profile.
- Resource identifiers.
- Operation ID và correlation ID.
- Cost center và data classification.
- Policy decision và approval reference.

Context cần có nguồn sở hữu rõ. Ví dụ service ID được tạo một lần và dùng xuyên suốt; owner team được xác minh từ directory; resource ID được trả từ provider adapter. Không nên để mỗi bước tự tạo identifier khác nhau mà không có mapping.

Portal không nên yêu cầu developer nhập lại cùng một dữ liệu nếu đã có trong catalog hoặc identity context. Tuy nhiên, dữ liệu nhạy cảm phải được truyền qua secret reference hoặc secure channel, không đưa vào URL, log hoặc event công khai.

## 12. Dùng API và adapter thay cho tự động hóa click UI

Automation qua giao diện web thường mong manh vì phụ thuộc layout, session và thay đổi frontend. Khi có API hoặc SDK được hỗ trợ, nên dùng contract đó.

Một integration adapter có thể chuẩn hóa:

- Authentication và authorization.
- Request/response schema.
- Error mapping.
- Timeout và retry.
- Idempotency.
- Rate limit và quota.
- Operation polling hoặc webhook.
- Provider correlation ID.
- Health và capability discovery.

Nếu hệ thống không có API, cần đánh giá khả năng hỗ trợ automation chính thức, export/import hoặc yêu cầu provider cung cấp interface phù hợp. Dùng browser automation cho workflow production có thể là giải pháp tạm thời nhưng cần owner, monitoring và kế hoạch thay thế.

Không nên xây một loạt script riêng chạy với credential cá nhân của developer. Automation cần workload identity, scope giới hạn và audit.

## 13. Phân biệt orchestration với việc gom tất cả logic vào một service

Orchestration không có nghĩa một service trung tâm phải chứa toàn bộ business logic của source control, cloud, CI/CD và secrets.

Một kiến trúc có thể gồm:

- API gateway hoặc platform API tiếp nhận request.
- Workflow engine quản lý state và sequencing.
- Capability service sở hữu contract của một hành trình.
- Adapter tích hợp provider-specific API.
- Event bus truyền trạng thái và notification.
- Catalog lưu metadata và ownership.
- Policy engine đánh giá guardrails.
- Observability liên kết trace, log và metric.

Mỗi component giữ ownership riêng. Workflow điều phối action và state; adapter hiểu provider; capability owner chịu trách nhiệm user outcome. Cách chia này giảm coupling và cho phép thay một provider mà không phải viết lại toàn bộ journey.

## 14. Xử lý partial failure và side effect

Một workflow nhiều bước không phải transaction database duy nhất. Nếu bước 5 thất bại sau khi bước 1–4 đã tạo resource, hệ thống cần biết giữ, retry, bù trừ hoặc yêu cầu can thiệp.

Ví dụ:

- Repository đã tạo.
- Pipeline đã cấu hình.
- Namespace provision thất bại do quota.
- Developer retry request và vô tình tạo repository thứ hai.

Để tránh điều này:

1. Tạo operation ID trước khi chạy workflow.
2. Dùng idempotency key cho các action có side effect.
3. Ghi checkpoint sau mỗi bước thành công.
4. Khi retry, kiểm tra kết quả đã có trước khi tạo lại.
5. Phân loại lỗi transient và permanent.
6. Dùng compensation khi có thể xóa an toàn.
7. Chuyển sang reconciliation khi kết quả provider chưa rõ.
8. Hiển thị rõ tài nguyên đã tạo và cách tiếp tục.

Không phải mọi bước đều có thể rollback. Nếu repository đã chứa commit hoặc resource đã được sử dụng, xóa tự động có thể gây mất dữ liệu. Compensation cần được thiết kế theo semantics từng action.

## 15. Approval là một bước có trạng thái, không phải một liên kết ticket

Một workflow có thể cần phê duyệt cho production, quota lớn hoặc quyền nhạy cảm. Nếu portal chỉ mở ticketing system, developer vẫn phải tự theo dõi và nhập lại thông tin.

Approval có thể được tích hợp bằng contract:

- Ai là requester?
- Resource hoặc action nào cần phê duyệt?
- Policy nào kích hoạt approval?
- Ai có quyền approve?
- Approval hết hạn khi nào?
- Có cần separation of duties không?
- Điều gì xảy ra khi request thay đổi sau khi approve?
- Approval reference được liên kết với operation ra sao?

Portal có thể hiển thị WaitingApproval và người có quyền thực hiện quyết định trong hệ thống phù hợp. Nếu tổ chức giữ approval trong công cụ ticketing, adapter vẫn cần đồng bộ trạng thái và correlation thay vì chỉ mở một URL.

## 16. Xây dựng trải nghiệm nhất quán trên portal, CLI và API

Một IDP có thể có nhiều entry point, nhưng contract và trạng thái cần nhất quán.

- Portal phù hợp với discovery, form và theo dõi tiến độ.
- CLI phù hợp với developer thích thao tác từ terminal và automation.
- API phù hợp với integration và pipeline.
- ChatOps có thể là entry point nếu identity, approval và audit được bảo đảm.

Tất cả entry point nên gọi cùng capability contract. Không nên có một logic riêng trong portal, một script riêng trong CLI và một workflow khác trong ChatOps cho cùng một hành động. Điều đó tạo ra hành vi khác nhau và khó hỗ trợ.

Người dùng cần có thể bắt đầu request ở một entry point và theo dõi operation qua entry point khác nếu policy cho phép.

## 17. Ownership và support boundary trong workflow liên nhóm

Một workflow có thể đi qua platform, infrastructure, security và application team. Nếu không có ownership, người dùng lại phải tự tìm người để phối hợp.

Cần chỉ rõ:

- Capability owner chịu trách nhiệm end-to-end journey.
- Integration owner chịu trách nhiệm adapter và provider contract.
- Infrastructure owner chịu trách nhiệm resource nền tảng.
- Application/service owner chịu trách nhiệm metadata và kết quả service.
- Security/control owner định nghĩa policy và exception.
- Incident commander điều phối khi nhiều nhóm cùng tham gia.

Workflow nên gắn owner vào từng bước và cung cấp escalation path. Khi provider lỗi, capability owner vẫn điều phối trải nghiệm và thông tin cho người dùng; integration owner điều tra connector; provider owner xử lý hệ thống gốc.

## 18. Error message phải giúp người dùng hành động

Thông báo lỗi như “Request failed” hoặc “See cloud console” buộc developer tự điều tra.

Một lỗi hữu ích nên cho biết:

- Operation và bước nào thất bại.
- Nguyên nhân đã biết.
- Có thể retry hay không.
- Có resource nào đã được tạo.
- Cần người dùng hay owner nào hành động.
- Link tới runbook hoặc hướng dẫn phù hợp.
- Correlation ID để support điều tra.
- Dữ liệu nhạy cảm nào không được đưa vào ticket.

Ví dụ:

~~~json
{
  "operationId": "op-1042",
  "step": "provision-development-environment",
  "status": "waiting",
  "reasonCode": "QUOTA_EXCEEDED",
  "message": "Development quota is currently exhausted for this team.",
  "nextAction": {
    "type": "request-quota-review",
    "owner": "team-infrastructure-capacity"
  },
  "retryable": false,
  "completedSteps": [
    "create-repository",
    "generate-project",
    "configure-pipeline"
  ]
}
~~~

Thông tin hiển thị cho developer cần đủ để hành động nhưng không lộ credential, provider response nhạy cảm hoặc nội bộ không cần thiết.

## 19. Observability xuyên suốt operation

Khi các bước nằm ở nhiều hệ thống, cần một cách liên kết log, metric và trace.

Mỗi operation nên có:

- Operation ID.
- Correlation ID.
- Trace ID hoặc trace context.
- Service ID.
- Actor/workload identity.
- Step ID.
- Provider request ID.
- Resource references.
- Policy decision reference.

Các metric quan trọng:

- Journey completion rate.
- End-to-end duration.
- Queue wait time.
- Duration theo step.
- Failure rate theo integration.
- Retry và reconciliation count.
- Manual intervention rate.
- Operation age và stuck operation.
- Số request bị chặn bởi policy hoặc quota.

Không nên chỉ có dashboard riêng cho từng provider. Cần một view từ góc nhìn operation để thấy thời gian chờ và điểm lỗi trong toàn bộ journey.

## 20. Reliability và failure containment

Orchestration tạo dependency mới nên cần bảo vệ workflow khỏi lỗi lan truyền.

Các cơ chế:

- Timeout và deadline cho từng step.
- Circuit breaker theo provider hoặc operation class.
- Retry có giới hạn, backoff và jitter.
- Bulkhead cho worker pool và integration.
- Queue capacity và backpressure.
- Idempotency cho side effect.
- Reconciliation khi kết quả không chắc chắn.
- Pause/resume khi chờ dependency hoặc approval.
- Dead-letter queue và quy trình replay có kiểm soát.
- Graceful degradation cho capability không liên quan.

Nếu Git provider lỗi, workflow tạo repository có thể chờ hoặc thất bại có kiểm soát; catalog read và operation history vẫn có thể hoạt động. Không nên để một provider outage làm toàn bộ portal không truy cập được.

## 21. Security: không biến orchestration thành quyền admin tập trung

Workflow engine thường có quyền thực hiện action thay mặt developer. Đây là một boundary bảo mật quan trọng.

Cần bảo đảm:

- Requester được xác thực và authorization theo resource.
- Workflow không nhận quyền cao hơn mức cần thiết.
- Adapter dùng workload identity và credential ngắn hạn.
- Scope được giới hạn theo team, service và environment.
- Approval được kiểm tra ở server-side.
- Plugin/action được allowlist và review.
- Input được validate, không thực thi script tùy ý.
- Secret được tham chiếu, không truyền qua log hoặc event.
- Audit ghi actor, action, target, policy và outcome.
- Workflow có thể bị revoke hoặc dừng khi có incident.

Không nên dùng một credential admin chung cho mọi workflow chỉ để đơn giản hóa tích hợp. Nếu workflow engine có quyền quá rộng, một lỗi authorization hoặc input injection có thể tác động toàn bộ tổ chức.

## 22. Khi nào vẫn nên giữ liên kết tới công cụ chuyên dụng?

Không cần loại bỏ mọi link. Một số công cụ có UI chuyên biệt phù hợp cho công việc chuyên sâu.

Có thể giữ link khi:

- Người dùng cần điều tra sâu một resource.
- Công cụ chuyên dụng có UI tốt hơn và không có hành trình lặp lại cần orchestration.
- Thao tác hiếm, khó chuẩn hóa hoặc có rủi ro cao.
- Người dùng cần quyền truy cập trực tiếp theo policy.
- Link là phần bổ sung sau khi workflow hoàn tất.

Tuy nhiên, link nên có ngữ cảnh. Ví dụ, mở cloud console đúng resource, registry đúng digest hoặc dashboard đúng service và time range. Tránh đưa người dùng tới trang chủ công cụ rồi bắt họ tìm lại dữ liệu.

Link deep-link là cách cải thiện discovery và điều hướng; nó vẫn không thay thế operation state hoặc workflow khi có nhiều bước cần phối hợp.

## 23. Maturity model: từ link hub tới platform capability

Có thể đánh giá mức trưởng thành theo các giai đoạn:

| Mức | Đặc điểm | Trải nghiệm developer |
|---|---|---|
| 0. Fragmented tools | Công cụ và quy trình rời rạc | Tự tìm, tự phối hợp |
| 1. Link hub | Portal tập hợp liên kết và tài liệu | Tìm công cụ nhanh hơn |
| 2. Unified entry | Form/API chuẩn cho một số action | Bắt đầu có self-service |
| 3. Orchestrated journey | Workflow nhiều bước, state và recovery | Hoàn thành hành trình đầu cuối |
| 4. Productized platform | Contract, ownership, SLO, metrics và lifecycle | Có thể tự phục vụ và tin cậy |
| 5. Adaptive platform | Policy, capacity và recommendation dựa trên telemetry | Tối ưu liên tục theo nhu cầu |

Maturity không nên được đánh giá bằng số lượng tính năng. Một capability ở mức 3 nhưng có workflow không ổn định chưa thể xem là productized. Cần đo theo journey và mức độ hỗ trợ thực tế.

## 24. Chuyển từ link hub sang self-service theo từng bước

Không cần viết lại portal ngay. Có thể tiến hóa theo lộ trình:

1. Inventory các link và công cụ hiện có.
2. Xác định developer journey nào có nhiều handoff nhất.
3. Đo baseline: thời gian, ticket, lần nhập dữ liệu và lỗi.
4. Chọn một workflow có scope rõ.
5. Xác định API/contract và owner của từng dependency.
6. Xây operation model và correlation ID.
7. Tự động hóa một số bước lặp lại.
8. Bổ sung state, error handling và recovery.
9. Tích hợp policy, approval và audit.
10. Đo completion và developer effort.
11. Mở rộng sang journey tương tự.
12. Giữ deep-link cho tác vụ chuyên sâu hoặc ít lặp lại.

Nên ưu tiên journey có giá trị cao và khả năng tích hợp đủ tốt. Nếu dependency chưa có API, có thể tạo một action có phạm vi nhỏ hoặc làm việc với owner để xây contract trước.

## 25. Ví dụ sự cố: tạo service qua nhiều link

Một developer được hướng dẫn mở portal, bấm link tạo repository, sau đó mở CI/CD để tạo pipeline, vào cloud console xin namespace, mở secret manager tạo credential và cuối cùng tự deploy.

Sự cố xảy ra:

- Repository được tạo dưới personal namespace thay vì organization.
- Pipeline không có quyền đọc registry.
- Namespace được cấp nhưng thiếu workload identity.
- Secret được tạo nhưng chưa được mount vào workload.
- Developer deploy lại nhiều lần và tạo resource trùng.
- Không có một operation ID để liên kết các bước.
- Support team phải hỏi từng hệ thống để tái dựng lịch sử.

Nguyên nhân gốc không phải một nút bấm bị thiếu. Thiết kế đã giao trách nhiệm điều phối cho developer và không có contract xuyên suốt.

Cách khắc phục:

1. Tạo một service request có schema.
2. Xác minh owner và organization trước khi tạo repository.
3. Tạo operation record và correlation ID.
4. Workflow gọi repository, CI/CD và provisioning adapters.
5. Mỗi bước ghi output và state.
6. Identity/secret được cấu hình theo workload scope.
7. Deployment được theo dõi tới khi health check pass.
8. Portal hiển thị kết quả, resource references và runbook.
9. Khi lỗi, workflow tiếp tục từ checkpoint hoặc yêu cầu action rõ ràng.
10. Audit liên kết actor, policy và provider request.

## 26. Ví dụ sự cố: một bước thành công nhưng người dùng không biết

Giả sử cloud provider đã tạo database nhưng response bị timeout. Người dùng thấy portal không có kết quả và nhấn submit lại. Lần thứ hai tạo thêm database.

Trong link hub, không có nơi lưu trạng thái chung hoặc kiểm tra side effect. Trong IDP có orchestration, workflow ghi operation ID và idempotency key trước khi gọi provider. Khi timeout, adapter tìm resource theo operation reference, xác định database đã tồn tại và cập nhật operation thành PartiallyCompleted hoặc Succeeded sau khi xác minh postcondition.

Bài học: người dùng không nên phải suy đoán một thao tác đã thành công hay chưa. Workflow cần có state bền vững và reconciliation.

## 27. Ví dụ thiết kế operation contract

Một request có thể mô tả hành trình thay vì chỉ một action đơn lẻ:

~~~yaml
apiVersion: platform.example/v1
kind: ServiceBootstrapRequest
metadata:
  serviceId: orders-api
  ownerTeam: team-commerce
spec:
  template:
    id: web-service
    version: 2.4.0
  source:
    provider: git
    organization: commerce
  runtime:
    profile: standard
    environment: development
  delivery:
    pipeline: standard-build-deploy
  integrations:
    observability: default
    secrets: workload-identity
~~~

Workflow engine có thể chuyển request thành các step và lưu kết quả từng bước. Contract cần validate field, enum, owner và permission trước khi chạy. Không nên cho người dùng truyền shell command hoặc URL tùy ý vào request.

Operation response:

~~~json
{
  "operationId": "op-1042",
  "serviceId": "orders-api",
  "status": "running",
  "currentStep": "provision-environment",
  "completedSteps": [
    "validate-request",
    "create-repository",
    "generate-project",
    "configure-pipeline"
  ],
  "links": {
    "status": "/platform/v1/operations/op-1042",
    "service": "/platform/v1/services/orders-api"
  }
}
~~~

Đây là ví dụ minh họa. Contract thực tế cần định nghĩa state transitions, link authorization, retention và error schema.

## 28. Đo lường việc giảm coordination tax

Để chứng minh chuyển từ link hub sang platform capability tạo giá trị, cần đo trước và sau.

| Chỉ số | Link hub baseline | Self-service target |
|---|---|---|
| Time to first deploy | Thời gian từ yêu cầu tới deployment | Giảm thời gian end-to-end |
| Manual handoffs | Số lần chuyển team/ticket | Giảm handoff |
| Re-entered fields | Số lần nhập lại metadata | Dữ liệu truyền qua contract |
| Workflow completion | Người dùng tự tổng hợp kết quả | Operation có kết quả xác minh |
| Manual intervention | Số bước cần platform engineer | Giảm can thiệp lặp lại |
| Failure diagnosis | Thời gian tìm hệ thống gây lỗi | Correlation và step-level evidence |
| Duplicate resources | Resource trùng do retry mù | Idempotency và reconciliation |
| Developer effort | Thao tác và chờ thủ công | Giảm effort và context switching |
| Support routing | Số lần chuyển ticket | Owner và escalation rõ |
| Adoption | Lượt click portal | Journey completion và repeat usage |

Cần đo cả waiting time và active work time. Một journey có thể nhanh hơn nhờ giảm approval wait, nhưng thao tác kỹ thuật không thay đổi; cả hai đều có giá trị nhưng cần được phân tích riêng.

## 29. Tiêu chí nghiệm thu một self-service journey

Một journey không nên được xem là hoàn chỉnh chỉ vì portal có form và các link cần thiết.

Tiêu chí nghiệm thu:

- Người dùng hiểu mục tiêu, điều kiện và kết quả.
- Input được validate trước khi tạo side effect.
- Identity và owner được xác minh.
- Policy và approval được áp dụng ở đúng bước.
- Workflow có operation ID và state bền vững.
- Các action có timeout, retry và idempotency phù hợp.
- Dependency có adapter và contract được hỗ trợ.
- Partial failure có recovery hoặc compensation.
- Portal/CLI/API hiển thị trạng thái nhất quán.
- Error message có reason code và next action.
- Observability liên kết được các bước.
- Resource có owner, metadata và lifecycle.
- Runbook và support path được công bố.
- Journey được đo bằng completion, lead time và developer effort.
- Có cách disable hoặc rollback khi workflow gây sự cố.

## 30. Những sai lầm cần tránh

- **Đồng nhất portal với platform:** giao diện đẹp không thay thế orchestration.
- **Đo số lượng link:** không phản ánh công việc hoàn thành.
- **Bắt developer nhập lại metadata:** tăng lỗi và context switching.
- **Không có operation state:** người dùng không biết request đang ở đâu.
- **Tích hợp bằng click automation mong manh:** thay đổi UI làm workflow hỏng.
- **Không có idempotency:** retry có thể tạo resource trùng.
- **Không xử lý partial failure:** một bước lỗi khiến người dùng làm lại tất cả.
- **Gom mọi logic vào core:** tạo coupling và blast radius lớn.
- **Không có owner end-to-end:** các nhóm đẩy trách nhiệm cho nhau.
- **Chỉ có status cuối:** không thể biết bước nào hoàn tất hoặc thất bại.
- **Bỏ qua approval contract:** người dùng vẫn phải tự theo dõi ticket.
- **Không truyền correlation ID:** support phải tái dựng lịch sử thủ công.
- **Tự động hóa quá rộng ngay từ đầu:** scope lớn và khó vận hành.
- **Xóa mọi link chuyên dụng:** làm mất khả năng điều tra sâu của công cụ gốc.
- **Đánh dấu thành công khi mới tiếp nhận request:** che giấu backlog và operation chưa hoàn tất.

## 31. Tiêu chí của một IDP không còn là link hub

Một IDP giải quyết được vấn đề phối hợp thường có:

- Developer journey được xác định từ đầu vào tới kết quả cuối.
- Discovery, action và orchestration được phân biệt rõ.
- API/adapter contract cho các hệ thống tham gia.
- Một operation ID và context chung xuyên suốt workflow.
- State machine thể hiện từng bước, partial failure và recovery.
- Idempotency, timeout, retry và reconciliation cho side effect.
- Policy, identity, approval và audit được tích hợp.
- Ownership cho capability, integration và từng dependency.
- Portal, CLI và API dùng cùng contract.
- Error message có nguyên nhân, owner và next action.
- Observability liên kết request, workflow, provider và resource.
- Resource metadata, catalog và lifecycle được cập nhật tự động.
- Runbook, support boundary và escalation rõ.
- Failure isolation để một integration không làm sập toàn bộ journey.
- Metrics đo end-to-end completion, lead time, handoff và developer effort.
- Deep-link vẫn được dùng cho điều tra hoặc tác vụ chuyên sâu, có context phù hợp.

Khi IDP chỉ tập hợp liên kết, developer vẫn là người tích hợp các công cụ và điều phối công việc. Khi nền tảng cung cấp workflow có contract, trạng thái, policy, ownership và recovery, các hệ thống chuyên dụng có thể tiếp tục tồn tại nhưng developer được trải nghiệm một hành trình thống nhất. Giá trị của IDP được thể hiện ở công việc hoàn thành nhanh hơn, ít handoff hơn, lỗi dễ chẩn đoán hơn và kết quả có thể kiểm chứng từ đầu tới cuối.

