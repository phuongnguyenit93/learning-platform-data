# Chọn hành trình đầu tiên theo nhu cầu có giá trị và dễ kiểm chứng

Triển khai Internal Developer Platform (IDP) thường bắt đầu với nhiều ý tưởng: tạo service từ template, cấp database tự phục vụ, chuẩn hóa pipeline, mở developer portal, quản lý secret, cung cấp môi trường preview hoặc tự động hóa quyền truy cập. Nếu cố triển khai tất cả cùng lúc, platform team dễ tạo ra một danh mục capability lớn nhưng chưa giải quyết trọn vẹn nhu cầu cụ thể nào. Developer phải học nhiều công cụ, còn tổ chức khó chứng minh thay đổi đã tạo ra giá trị.

Một cách khởi đầu hiệu quả là chọn một hành trình developer (developer journey) có nhu cầu rõ, xuất hiện đủ thường xuyên, gây tốn thời gian hoặc tạo rủi ro đáng kể, đồng thời có kết quả đầu-cuối dễ quan sát. Hành trình đầu tiên cần đủ hẹp để hoàn thiện và đo lường, nhưng đủ có ý nghĩa để chứng minh IDP giúp developer hoàn thành công việc tốt hơn.

Bài viết hướng dẫn cách tìm nhu cầu, xác định journey, xây dựng value hypothesis, đánh giá giá trị và khả năng kiểm chứng, chọn phạm vi pilot, xác nhận readiness, thiết lập success criteria/guardrails và mở rộng theo từng wave. Ví dụ xuyên suốt là hành trình tạo một service Go API mới từ yêu cầu ban đầu tới repository, pipeline và deployment staging đã được xác minh.

## Bắt đầu từ nhu cầu developer, không bắt đầu từ danh sách công cụ

IDP là sản phẩm nội bộ phục vụ developer. Vì vậy, lựa chọn đầu tiên nên xuất phát từ công việc developer cần hoàn thành và trở ngại đang gặp. Việc một công cụ mới có nhiều tính năng hoặc một team platform muốn triển khai một công nghệ không tự nó tạo thành lý do đủ mạnh để ưu tiên.

### Tìm nhu cầu trong công việc thực tế

Nguồn khám phá có thể gồm:

- phỏng vấn developer, tech lead và engineering manager;
- quan sát một yêu cầu tạo service hoặc môi trường từ lúc bắt đầu đến khi hoàn tất;
- phân tích ticket, approval, handoff và thời gian chờ;
- xem pipeline failure, provisioning retry và incident liên quan;
- đọc câu hỏi lặp lại trong chat, office hour và support channel;
- xem service catalog để tìm các bước cấu hình giống nhau giữa nhiều team;
- khảo sát developer mới và team đang migration;
- xem audit trail của các thao tác cấp quyền, tạo resource và deploy.

Không nên chỉ hỏi “Bạn muốn platform có tính năng gì?”. Câu hỏi đó thường thu được danh sách giải pháp mà chưa làm rõ vấn đề. Hãy hỏi developer đang cố hoàn thành việc gì, bước nào mất thời gian, họ phải chờ ai, điều gì thường thất bại và họ dùng workaround nào.

### Câu hỏi phỏng vấn có ích

| Câu hỏi | Điều cần tìm hiểu |
| --- | --- |
| Lần gần nhất bạn tạo một service hoặc môi trường mới diễn ra thế nào? | Journey hiện tại và các bước thật |
| Bạn bắt đầu từ đâu và biết phải làm gì tiếp theo bằng cách nào? | Discovery, tài liệu và ownership |
| Bước nào phải mở ticket hoặc nhờ team khác? | Handoff và thời gian chờ |
| Có bước nào phải nhập lại cùng một thông tin ở nhiều nơi? | Duplication và khả năng tích hợp |
| Bạn thường gặp lỗi hoặc phải làm lại ở bước nào? | Failure mode và rework |
| Có điều gì bạn phải tự tìm workaround? | Nhu cầu chưa được hỗ trợ |
| Khi nào bạn biết công việc đã hoàn tất và có thể tiếp tục? | Outcome và evidence |
| Nếu quy trình tốt hơn, điều gì sẽ thay đổi trong công việc hằng ngày? | Giá trị mong đợi |

Yêu cầu người tham gia kể lại một trường hợp gần đây, tốt nhất có thể đối chiếu với ticket, pipeline hoặc operation history. Ý kiến chung như “deploy đang chậm” hữu ích để mở đầu, nhưng chưa đủ để thiết kế journey có thể kiểm chứng.

### Phân biệt pain point với giải pháp được đề xuất

Developer có thể nói “chúng tôi cần một portal”, nhưng vấn đề thực tế có thể là không biết service owner, không có quyền tạo database, hoặc phải copy cấu hình từ project cũ. Portal chỉ là một cách giải quyết. Platform team nên ghi lại:

- **Need:** developer muốn hoàn thành việc gì?
- **Pain:** điều gì cản trở hoặc làm giảm chất lượng?
- **Current workaround:** hiện họ giải quyết bằng cách nào?
- **Desired outcome:** kết quả tốt hơn được nhận biết ra sao?
- **Potential capability:** IDP có thể cung cấp năng lực nào?

Giữ riêng need và solution giúp tránh chọn journey chỉ vì một công nghệ đang sẵn có.

## Xác định developer journey đầu-cuối

Một journey mô tả chuỗi bước developer thực hiện để đạt một kết quả công việc. Journey tốt có trigger, actor, các bước, dependency, điểm chờ, failure path và terminal outcome rõ ràng.

### Chọn một đơn vị journey cụ thể

Ví dụ về các hành trình có thể cân nhắc:

| Journey | Trigger | Outcome có thể xác minh |
| --- | --- | --- |
| Tạo service mới | Team có nhu cầu tạo service | Repository, catalog entry và deployment staging sẵn sàng |
| Cấp database cho service | Service cần persistence | Database được tạo, kết nối và policy được xác minh |
| Tạo preview environment | Pull request cần môi trường thử nghiệm | Environment có URL và test có thể chạy |
| Cấp workload identity | Workload cần gọi API hoặc cloud service | Identity được cấp đúng scope và request test thành công |
| Phát hành production | Release được phê duyệt | Artifact đúng digest được deploy và health gate đạt |
| Onboard developer mới | Nhân sự bắt đầu làm việc | Developer truy cập repo, môi trường và workflow cần thiết |

Không chọn một phạm vi quá rộng như “developer làm việc từ lúc onboard tới production”. Nó chứa nhiều actor, policy và outcome khác nhau. Cũng không chọn một thao tác quá nhỏ như “tạo repository” nếu vấn đề developer thực sự gặp nằm ở việc cấu hình pipeline và triển khai tiếp theo.

### Vẽ journey hiện tại

Một journey map cơ bản ghi:

1. Trigger và điều kiện bắt đầu.
2. Actor chịu trách nhiệm ở mỗi bước.
3. Hệ thống/API/ticket được sử dụng.
4. Input và output của từng bước.
5. Thời gian thao tác và thời gian chờ.
6. Approval, handoff và dependency.
7. Failure/retry/rework path.
8. Terminal state và bằng chứng hoàn tất.

Ví dụ journey tạo service hiện tại:

```mermaid
flowchart TD
    A[Team cần service mới] --> B[Đọc tài liệu và tìm template]
    B --> C[Copy repository mẫu]
    C --> D[Điền metadata và tạo catalog ticket]
    D --> E[Chờ owner/platform review]
    E --> F[Tạo namespace và resource request]
    F --> G[Nhờ platform cấu hình pipeline]
    G --> H[Sửa build/deploy config]
    H --> I[Deploy staging]
    I --> J[Kiểm tra rollout và health]
    J --> K[Service sẵn sàng cho bước phát triển tiếp]
```

Ở mỗi bước, cần xác minh thời gian thực tế và người chịu trách nhiệm. Một bước “chờ platform” có thể gồm nhiều hàng đợi hoặc phụ thuộc không được ghi nhận trong ticket.

### Vẽ journey mục tiêu

Journey mục tiêu nên giảm handoff nhưng vẫn giữ approval và policy cần thiết:

```mermaid
flowchart TD
    A[Developer chọn golden path] --> B[Nhập service metadata]
    B --> C[IDP validate owner, policy và naming]
    C --> D[Generate repository và pipeline]
    D --> E[Provision namespace và dependency]
    E --> F[Register catalog và access]
    F --> G[Deploy staging]
    G --> H[Verify rollout, smoke test và health]
    H --> I[Trả service URL, evidence và next steps]
```

Không giả định mọi bước đều tức thời hoặc không cần người phê duyệt. Journey mục tiêu có thể giữ approval cho resource nhạy cảm, nhưng cần hiển thị ai phê duyệt, dữ liệu nào cần cung cấp và trạng thái đang chờ.

## Xây dựng value hypothesis

Value hypothesis kết nối một nhu cầu cụ thể với thay đổi dự kiến và kết quả có thể đo. Nó giúp team tránh triển khai capability mà không biết thành công sẽ trông như thế nào.

### Cấu trúc hypothesis

Một mẫu đơn giản:

> Với [nhóm developer/workload], nếu chúng ta cung cấp [capability/journey] để giảm [pain point], thì [outcome] sẽ cải thiện từ [baseline] tới [target] trong [time window], mà không làm xấu đi [guardrail].

Ví dụ:

> Với các team tạo Go HTTP API mới, nếu cung cấp golden path tạo repository, pipeline và staging namespace từ một request đã được kiểm tra, thì median thời gian từ request hợp lệ tới deployment staging đã xác minh sẽ giảm từ baseline 4 ngày xuống dưới 2 ngày trong pilot 8 tuần, trong khi security policy violation và change failure không tăng.

### Thành phần cần ghi rõ

- nhóm developer và loại workload;
- pain point và bằng chứng hiện tại;
- capability/intervention được cung cấp;
- metric chính và công thức;
- baseline và target;
- cửa sổ quan sát;
- guardrail về security, reliability, cost và support;
- giả định và rủi ro;
- owner chịu trách nhiệm xác minh.

Target là giả thuyết để định hướng pilot, không phải con số được chọn để làm báo cáo đẹp. Nếu baseline chưa đáng tin, bước đầu có thể là đo baseline thay vì cam kết mức giảm cụ thể.

### Phân biệt value cho developer và value cho tổ chức

| Góc nhìn | Giá trị có thể tạo ra | Ví dụ metric |
| --- | --- | --- |
| Developer | Ít phải chờ, ít thao tác lặp, dễ tìm cách làm đúng | Time to first deployment, active effort, satisfaction |
| Application team | Quy trình ổn định và ít rework | First-pass success, support tickets, deployment lead time |
| Platform team | Ít yêu cầu thủ công và dễ vận hành | Manual fulfillment hours, workflow success, cost to serve |
| Security/operations | Policy nhất quán và audit tốt hơn | Policy compliance, exception rate, change failure |
| Organization | Delivery nhanh hơn với rủi ro được kiểm soát | Lead time, reliability, cost per service |

Một hành trình đầu tiên nên có ít nhất một outcome mà developer quan tâm trực tiếp và một guardrail mà tổ chức cần bảo vệ. Giảm ticket cho platform team nhưng khiến developer phải làm nhiều bước thủ công hơn không phải là cải thiện toàn diện.

## Đánh giá giá trị của các journey ứng viên

Thường có nhiều nhu cầu hợp lý nhưng platform team không thể làm tất cả cùng lúc. Cần một cách ưu tiên minh bạch để chọn journey đầu tiên.

### Tiêu chí ưu tiên

| Tiêu chí | Câu hỏi đánh giá | Dấu hiệu điểm cao |
| --- | --- | --- |
| User pain | Vấn đề có thường xuyên và gây khó chịu đáng kể không? | Nhiều team nêu cùng pain, có ticket/rework evidence |
| Business value | Nếu cải thiện, công việc hoặc mục tiêu nào được hưởng lợi? | Ảnh hưởng trực tiếp tới delivery, reliability hoặc compliance |
| Frequency | Journey xảy ra bao nhiêu lần? | Nhiều service/team có nhu cầu lặp lại |
| Time/cost impact | Hiện mất bao nhiêu active effort và wait time? | Baseline cho thấy chi phí cơ hội đáng kể |
| Reach | Bao nhiêu developer/service có thể sử dụng? | Có nhiều consumer tương đồng |
| Verifiability | Có thể xác nhận outcome bằng event hoặc evidence không? | Trigger, terminal state và source dữ liệu rõ |
| Feasibility | Platform team có thể hoàn thiện end-to-end trong pilot không? | Dependency và ownership đã rõ |
| Risk/manageability | Có thể giới hạn blast radius và rollback không? | Phạm vi hẹp, policy và recovery đã sẵn sàng |
| Reusability | Capability có thể tái sử dụng cho journey khác không? | Tạo primitive/golden path dùng chung |
| Learning value | Pilot có giúp kiểm tra giả định quan trọng không? | Có thể học về adoption, integration và support model |

### Dùng scoring để hỗ trợ, không thay thế phán đoán

Có thể chấm từng tiêu chí từ 1 đến 5 và áp dụng trọng số. Một công thức minh họa:

`priority_score = sum(weight_i * score_i) / sum(weight_i)`

Trọng số cần phản ánh mục tiêu giai đoạn. Với hành trình đầu tiên, verifiability và feasibility có thể được ưu tiên cao vì team cần chứng minh outcome và hoàn thiện delivery path. Ở giai đoạn sau, reach hoặc strategic value có thể quan trọng hơn.

Ví dụ scoring giả định:

| Journey ứng viên | Pain 20% | Value 20% | Reach 15% | Verify 20% | Feasible 15% | Learning 10% | Điểm / 5 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Tạo Go API mới | 4 | 4 | 4 | 5 | 4 | 5 | 4,30 |
| Cấp production database | 5 | 5 | 3 | 4 | 2 | 4 | 3,95 |
| Preview environment cho mọi repo | 4 | 4 | 5 | 3 | 2 | 4 | 3,65 |
| Onboard toàn bộ nhân viên mới | 3 | 4 | 5 | 3 | 2 | 3 | 3,40 |

Điểm chỉ minh họa cách so sánh. Không nên coi chênh lệch 4,30 và 3,95 là độ chính xác khoa học. Hãy ghi lý do cho từng điểm, độ tin cậy của evidence và những tiêu chí có thể loại một ứng viên dù tổng điểm cao.

### Dùng hard gate cho điều kiện bắt buộc

Một journey không nên được chọn chỉ vì điểm trung bình cao nếu:

- chưa có owner cho một dependency critical;
- không thể xác minh outcome;
- cần quyền production quá rộng hoặc chưa có security approval;
- không có cách xử lý partial failure;
- không có team consumer sẵn sàng tham gia pilot;
- không thể giới hạn blast radius;
- dữ liệu baseline không thể thu thập hợp pháp hoặc đáng tin.

Hard gate giúp tránh việc điểm tốt ở reach hoặc business value bù cho một rủi ro không thể chấp nhận.

## Chọn hành trình đầu tiên có thể kiểm chứng

Hành trình đầu tiên cần đạt cân bằng giữa ý nghĩa và khả năng hoàn thiện. Một pilot quá nhỏ có thể chỉ chứng minh API hoạt động; một pilot quá lớn có thể kéo dài, có nhiều phụ thuộc và không biết thành phần nào tạo ra kết quả.

### Dấu hiệu của journey phù hợp

- Có một nhóm developer xác định và sẵn sàng sử dụng.
- Pain point được lặp lại và có bằng chứng.
- Trigger và terminal outcome quan sát được.
- Có dữ liệu baseline hoặc có thể thu thập baseline trong thời gian ngắn.
- Các hệ thống cần tích hợp có owner và API/contract rõ.
- Có thể hoàn thiện một luồng đầu-cuối, không chỉ một màn hình hoặc một endpoint.
- Có thể thử trong development/staging trước khi tác động production.
- Có thể đo success, failure, time, manual effort và guardrail.
- Có fallback/manual path trong pilot.
- Có thể tắt hoặc rollback capability mà không làm mất dữ liệu quan trọng.

### Journey quá rộng và quá hẹp

| Phạm vi | Vấn đề | Cách điều chỉnh |
| --- | --- | --- |
| “Tự động hóa toàn bộ SDLC” | Quá nhiều actor, hệ thống và outcome | Chọn một journey cụ thể như tạo service mới |
| “Xây developer portal” | Mô tả sản phẩm/công cụ, chưa mô tả nhu cầu | Chọn tác vụ developer hoàn thành qua portal |
| “Tạo repository” | Có thể không giải quyết phần provisioning/pipeline đang gây đau | Mở rộng tới terminal state có giá trị hơn |
| “Tạo service và deploy production cho mọi loại workload” | Rủi ro, policy và complexity quá lớn cho pilot đầu | Giới hạn language, workload type và environment |
| “Tạo Go API mới và deploy staging” | Outcome rõ, có thể giới hạn và đo | Ứng viên phù hợp để pilot nếu dependencies sẵn sàng |

## Đánh giá khả năng kiểm chứng trước khi bắt đầu

Khả năng kiểm chứng là khả năng xác nhận một journey đã đạt kết quả bằng dữ liệu đáng tin, không chỉ dựa trên lời kể hoặc trạng thái nút bấm.

### Xác định evidence cho từng bước

| Bước | Evidence có thể dùng | Câu hỏi xác minh |
| --- | --- | --- |
| Request accepted | Operation ID, accepted timestamp, request fingerprint | Request có hợp lệ và được ghi nhận không? |
| Repository created | Source control repository ID và URL | Repository có tồn tại và thuộc đúng owner không? |
| Pipeline configured | Pipeline ID, workflow revision, validation result | Pipeline có thể chạy với quyền đúng không? |
| Namespace provisioned | Cluster/namespace resource ID và observed state | Namespace có tồn tại ở đúng environment không? |
| Catalog registered | Service ID, owner, catalog revision | Service có discover được và owner hợp lệ không? |
| Deployment complete | Release digest, rollout condition, readiness | Đúng artifact đã chạy và đạt postcondition chưa? |
| Journey complete | Correlated evidence của các bước bắt buộc | Developer có thể tiếp tục công việc với service không? |

Mỗi evidence cần source, timestamp, scope và correlation ID. Không lấy `HTTP 202 Accepted` làm bằng chứng service đã sẵn sàng; không lấy pipeline green làm bằng chứng workload đang healthy.

### Kiểm tra dữ liệu đo lường có sẵn

Trước pilot, xác nhận:

- event có thể liên kết bằng journey/operation/service ID;
- timestamp có semantics rõ và đồng bộ;
- source system có retention đủ dài;
- duplicate/retry được phân biệt;
- trạng thái terminal được định nghĩa;
- dữ liệu failure và abandoned không bị mất;
- owner/team/workload metadata có thể snapshot;
- dashboard có thể drill-down để điều tra trường hợp bất thường.

Nếu thiếu telemetry, cần bổ sung instrumentation như một phần scope của pilot. Không nên đợi đến cuối pilot mới phát hiện không thể xác định lúc nào journey hoàn tất.

### Xác minh outcome bằng nhiều nguồn

Với journey tạo service, có thể đối chiếu operation record của IDP, repository API, catalog record và runtime control plane. Một nguồn tổng hợp có thể báo success sai nếu một connector chỉ ghi nhận request đã gửi. Cross-check giúp tránh đo một quy trình “thành công trên dashboard” nhưng resource thực tế chưa sẵn sàng.

## Chọn phạm vi pilot và consumer đầu tiên

Pilot nên kiểm tra giả thuyết trên một phạm vi có thể hỗ trợ sát. Chọn team chỉ vì họ thân platform team hoặc sẵn sàng nhanh có thể tạo selection bias; cần cân bằng giữa readiness và tính đại diện.

### Tiêu chí chọn pilot team

- có nhu cầu thực tế trong thời gian pilot;
- có service/workload phù hợp với journey;
- có owner và developer tham gia;
- sẵn sàng chia sẻ baseline và feedback;
- có thể cung cấp test/acceptance criteria;
- không có dependency đặc biệt khiến pilot không đại diện, hoặc dependency đó được ghi rõ;
- có capacity để xử lý issue và thay đổi quy trình;
- có support contact và escalation path.

Nên có một nhóm nhỏ nhưng đa dạng vừa đủ: một team giàu kinh nghiệm để phát hiện integration gap và một team ít quen platform để kiểm tra discoverability/documentation. Không nên pilot với quá nhiều team nếu platform chưa có khả năng hỗ trợ.

### Xác định in-scope và out-of-scope

Ví dụ scope cho golden path đầu tiên:

**In-scope**

- service Go HTTP API mới;
- repository nội bộ trong Git organization đã tích hợp;
- service catalog registration;
- pipeline build/test cơ bản;
- namespace development/staging;
- deployment staging và rollout verification;
- owner metadata, access group và observability baseline.

**Out-of-scope**

- migration service legacy;
- production database chứa dữ liệu nhạy cảm;
- multi-region deployment;
- workload batch hoặc GPU;
- custom network topology;
- tự động cấp production permission không qua approval.

Out-of-scope cần có lý do và hướng xử lý nếu pilot participant gặp trường hợp đó. Không để developer nghĩ capability hỗ trợ mọi workload khi thực tế chỉ hỗ trợ một profile.

### Xác định sample và thời gian pilot

Số lượng journey cần đủ để quan sát failure mode và trải nghiệm đa dạng. Không chọn số mẫu chỉ vì dễ đạt. Nếu volume thấp, có thể kéo dài thời gian hoặc bổ sung qualitative evidence, nhưng cần nói rõ giới hạn thống kê.

Pilot kết thúc khi đạt một trong các điều kiện đã định trước:

- đủ số journey và thời gian quan sát;
- đã kiểm tra các failure mode critical;
- success/guardrail criteria được đánh giá;
- có quyết định iterate, expand, pause hoặc stop.

Không kết thúc chỉ vì đã qua một ngày demo thành công.

## Kiểm tra readiness trước khi mở pilot

Một journey có thể có giá trị cao nhưng chưa sẵn sàng triển khai. Readiness check giúp phát hiện dependency, ownership và operational gap trước khi developer dựa vào capability.

### Readiness theo lớp

| Lớp | Câu hỏi cần trả lời |
| --- | --- |
| User need | Có consumer, pain evidence và owner cho pilot không? |
| Journey design | Trigger, step, exception và terminal state đã rõ chưa? |
| Platform capability | API, template, policy và resource profile đã sẵn sàng chưa? |
| Integration | Git, CI/CD, identity, catalog, cloud và observability có contract/owner không? |
| Security | Permission, secret handling, audit và approval đã được review chưa? |
| Reliability | Retry, idempotency, partial failure và recovery đã được kiểm thử chưa? |
| Support | Có runbook, on-call/escalation và support window không? |
| Measurement | Baseline, event, metric, denominator và dashboard đã có chưa? |
| Adoption | Tài liệu, onboarding, training và feedback channel sẵn sàng chưa? |
| Rollback | Có thể disable/rollback hoặc chuyển về manual path không? |

### Operational acceptance

Trước pilot, platform team nên chạy thử journey từ đầu đến cuối bằng một service test, bao gồm cả đường thành công và lỗi. Cần xác minh operation status phản ánh đúng resource state, retry không tạo resource trùng và developer có thể tìm được support path.

### Go/no-go gate

Một gate có thể yêu cầu:

- critical security checks pass;
- không còn blocker trong end-to-end provisioning;
- operation có thể theo dõi và recover;
- evidence terminal state được xác minh;
- support owner và runbook đã sẵn sàng;
- telemetry và baseline đủ để đánh giá;
- pilot consumer đã đồng ý scope và cách feedback;
- fallback path được kiểm tra.

Gate nên có owner và decision record. Không dùng một readiness score trung bình để bỏ qua critical security hoặc recovery blocker.

## Thiết lập success criteria và guardrails

Success criteria mô tả kết quả cần đạt để quyết định bước tiếp theo. Guardrails bảo vệ những yếu tố không được xấu đi trong quá trình tối ưu.

### Chọn một primary outcome

Primary outcome cần gắn trực tiếp với pain point. Với golden path tạo service, có thể là median time từ request hợp lệ tới staging deployment đã xác minh. Chọn quá nhiều primary metrics khiến pilot không có trọng tâm.

Secondary metrics giải thích cơ chế cải thiện, ví dụ:

- first-pass completion rate;
- human active effort;
- số manual handoff;
- retry và failure rate;
- time waiting for approval;
- support tickets per journey;
- developer satisfaction sau journey.

### Guardrails

| Nhóm | Ví dụ guardrail |
| --- | --- |
| Security | Không tăng policy bypass, secret exposure hoặc quyền vượt scope |
| Reliability | Không tăng change failure, deployment degradation hoặc recovery time |
| Quality | Generated project phải pass build/test/scan bắt buộc |
| Cost | Cost per successful journey nằm trong budget/threshold đã duyệt |
| Operations | Support load và on-call burden không vượt khả năng đội vận hành |
| Developer experience | Không tăng rework hoặc tạo bước khó hiểu sau khi tự phục vụ |

Ngưỡng cụ thể phải dựa trên baseline và risk appetite của tổ chức. Ví dụ “giảm 30% thời gian” không có ý nghĩa nếu đổi lại là nhiều deployment lỗi hơn.

### Đặt rule quyết định trước

| Kết quả | Quyết định có thể đưa ra |
| --- | --- |
| Primary outcome đạt, guardrails đạt, adoption có tín hiệu tốt | Expand sang cohort tiếp theo |
| Outcome cải thiện nhưng một guardrail suy giảm | Pause expansion, tìm nguyên nhân và khắc phục |
| Outcome không đổi, feedback cho thấy pain vẫn còn | Iterate journey hoặc thay giả thuyết |
| Failure nghiêm trọng/security issue | Stop hoặc rollback theo incident policy |
| Sample chưa đủ hoặc evidence thiếu | Extend pilot hoặc cải thiện instrumentation |

Không thay success criteria sau khi xem kết quả để biến pilot thành thành công. Nếu cần thay đổi, ghi rõ lý do và xem kết quả theo cả định nghĩa cũ lẫn mới khi có thể.

## Thiết kế rollout theo từng giai đoạn

Rollout là quá trình mở rộng capability tới nhiều consumer. Nó cần kế hoạch adoption, support, feedback, capacity và điều kiện promotion giữa các wave.

### Các wave rollout

| Wave | Đối tượng | Mục tiêu | Điều kiện chuyển tiếp |
| --- | --- | --- | --- |
| Internal alpha | Platform team và service test | Kiểm tra integration, failure handling và observability | Critical path hoạt động, blocker được xử lý |
| Design partner pilot | Một vài team có nhu cầu thật | Kiểm chứng journey và usability | Success/guardrail criteria đạt hoặc có plan iterate |
| Limited beta | Nhóm consumer tương đồng rộng hơn | Kiểm tra tính lặp lại và support model | Adoption và reliability ổn định |
| General availability | Các team đủ điều kiện | Cung cấp capability theo contract công bố | Runbook, SLO, ownership và support capacity sẵn sàng |
| Expansion | Workload/region/capability mới | Mở rộng phạm vi có kiểm soát | Mỗi profile mới có compatibility/evidence riêng |

Không nhất thiết mọi capability phải đi qua cùng số wave. Một thay đổi low-risk có thể rollout nhanh hơn; capability cấp production access cần kiểm soát chặt hơn.

### Rollout theo readiness, không chỉ theo danh sách team

Một team nên được đưa vào wave khi:

- workload phù hợp với profile hỗ trợ;
- owner đã xác nhận metadata;
- dependency và permission đáp ứng;
- team hiểu journey và support path;
- platform có capacity hỗ trợ;
- telemetry có thể ghi nhận adoption và outcome.

Không ép team có workload không phù hợp dùng golden path chỉ để tăng adoption percentage. Có thể cung cấp profile khác hoặc ghi nhận gap trong roadmap.

### Promotion gate giữa các wave

Trước khi mở rộng, xem:

- journey success rate và failure modes;
- P50/P90 completion time;
- manual support effort;
- adoption và repeat usage;
- security/reliability/cost guardrails;
- số lượng issue còn mở và tuổi issue;
- support/on-call capacity;
- documentation và self-service discoverability;
- feedback từ team có mức kinh nghiệm khác nhau.

Nếu pilot chỉ thành công nhờ platform engineer can thiệp thủ công liên tục, chưa thể coi journey đã sẵn sàng cho general availability. Cần đo và tách phần human assistance.

## Xây dựng adoption path cho developer

Capability có thể hoạt động tốt nhưng ít được dùng nếu developer không biết nó tồn tại, không hiểu khi nào nên dùng hoặc không tin vào kết quả.

### Discoverability

- đặt journey trong service catalog/portal theo công việc developer tìm kiếm;
- mô tả eligibility và kết quả sẽ nhận được;
- hiển thị owner, support path, version và lifecycle;
- cung cấp ví dụ đầu ra và thời gian dự kiến nếu có dữ liệu;
- liên kết từ tài liệu hiện tại và template/repository.

### Onboarding và first-use support

- hướng dẫn ngắn theo task, không yêu cầu đọc toàn bộ kiến trúc IDP;
- cung cấp example project và validation trước khi submit;
- giải thích permission/approval cần thiết;
- hiển thị tiến độ operation và next action;
- có office hour hoặc support channel trong pilot;
- thu feedback ngay sau khi hoàn tất hoặc gặp lỗi.

### Adoption không chỉ là số lần click

Các mức adoption có thể gồm:

1. **Awareness:** developer biết capability tồn tại.
2. **Eligibility:** service/team phù hợp và có quyền dùng.
3. **Activation:** hoàn tất journey đầu tiên.
4. **Repeat usage:** dùng lại trong trường hợp phù hợp.
5. **Habitual adoption:** capability trở thành cách làm mặc định.
6. **Advocacy:** developer giới thiệu hoặc đóng góp cải tiến.

Một click vào portal không chứng minh adoption. Cần đo activation và outcome, đồng thời phân biệt service được tạo từ template với service chỉ được mở trang template.

### Xử lý non-adoption

Nếu team không sử dụng, tìm hiểu nguyên nhân trước khi tăng truyền thông:

- capability không phù hợp workload;
- journey thiếu bước hoặc thiếu integration;
- developer không tin vào output;
- policy/approval vẫn gây chờ;
- tài liệu hoặc discoverability yếu;
- migration cost cao;
- team đã có quy trình tốt hơn;
- support hoặc reliability chưa đáp ứng.

Non-adoption là tín hiệu sản phẩm. Không mặc định developer chống thay đổi hoặc thiếu training.

## Quản lý feedback và cải tiến sau pilot

Feedback cần được kết nối với journey step, operation ID và cohort để platform team phân biệt vấn đề hệ thống với trường hợp cá biệt.

### Thu thập feedback đa dạng

- short survey sau journey;
- phỏng vấn pilot participant;
- observation session;
- support ticket và incident;
- portal search/no-result data;
- operation failure/retry logs;
- contribution/PR từ consumer;
- adoption funnel và repeat usage.

Không hỏi quá nhiều survey khiến developer mệt mỏi. Thu thập feedback tại thời điểm có ngữ cảnh và giữ mục đích sử dụng dữ liệu rõ ràng.

### Phân loại feedback

| Loại | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Journey gap | Thiếu bước cấu hình owner hoặc dependency | Sửa journey và validation |
| Usability | Không hiểu field hoặc trạng thái | Cải thiện copy, defaults và guidance |
| Reliability | Operation treo hoặc tạo resource trùng | Sửa workflow, retry/recovery |
| Policy friction | Approval không rõ hoặc scope quá rộng | Review policy/ownership, không bỏ guardrail tùy tiện |
| Capability gap | Workload cần profile chưa hỗ trợ | Ghi roadmap và đánh giá cohort mới |
| Documentation | Hướng dẫn không khớp phiên bản | Version docs và release notes |

### Close the loop

Sau khi nhận feedback, cần phản hồi cho consumer:

- issue đã được ghi nhận và owner là ai;
- có workaround an toàn hay không;
- thay đổi dự kiến ở phiên bản nào;
- cách xác nhận đã khắc phục;
- nếu không giải quyết, lý do và phương án thay thế.

Điều này giúp developer thấy feedback có tác dụng và tăng niềm tin vào platform product.

## Ví dụ end-to-end: chọn golden path tạo Go API mới

Platform team có bốn đề xuất ban đầu: cấp production database, tạo Go API mới, preview environment cho mọi repository và onboard toàn bộ developer mới. Sau phỏng vấn và phân tích ticket, team nhận thấy việc tạo service mới thường mất nhiều ngày do phải copy template, xin catalog registration, chờ pipeline setup và tự cấu hình staging.

### 1. Xác nhận nhu cầu

Ba team có nhu cầu tạo Go API trong quý tới. Mỗi team phải lặp lại các bước tương tự và có thể cung cấp ticket/pipeline history để xây baseline. Journey không bao gồm migration legacy.

### 2. Viết hypothesis

Nếu cung cấp golden path tạo repository, catalog entry, pipeline và staging namespace từ một request, median thời gian từ request hợp lệ tới staging deployment đã xác minh sẽ giảm ít nhất 25% so với baseline, trong khi security scan và deployment health không suy giảm.

### 3. Chấm điểm và áp dụng hard gate

Tạo Go API có pain và frequency đủ lớn, evidence rõ, integration sẵn có và có thể thử trong staging. Cấp production database có giá trị cao nhưng cần policy/data classification review lâu hơn; được đưa vào roadmap sau.

### 4. Chốt scope

Chỉ hỗ trợ Go HTTP API, Git organization hiện tại, catalog schema đã có, CI pipeline chuẩn và staging cluster. Production deployment và custom network nằm ngoài scope.

### 5. Xây baseline

Thu thập 12 tuần dữ liệu trước pilot: accepted request time, repository creation, pipeline ready, namespace ready, staging deployment verified, retry, manual intervention và support ticket. Kiểm tra event correlation và missing terminal state.

### 6. Chọn design partners

Chọn hai team: một team quen platform để kiểm tra integration và một team ít kinh nghiệm hơn để kiểm tra discoverability. Cả hai đều có nhu cầu thật và owner cam kết feedback.

### 7. Readiness gate

Test thành công và failure path: duplicate request, provider timeout, permission denial, partial provisioning, retry và cleanup. Xác minh operation status và resource state; runbook, support contact và dashboard đã sẵn sàng.

### 8. Chạy pilot và đo

Theo dõi primary outcome, first-pass success, human effort, security violation, deployment health, cost per successful journey và support load. Không tính thao tác hỗ trợ của platform engineer như self-service completion.

### 9. Quyết định

Nếu primary outcome đạt, guardrails đạt và team có thể hoàn tất journey không cần platform engineer can thiệp thường xuyên, mở beta cho các team Go API tương tự. Nếu outcome tốt nhưng một nhóm gặp lỗi do workload profile khác, giới hạn eligibility và cải thiện profile trước khi mở rộng.

### 10. Mở rộng có kiểm soát

Sau beta ổn định, bổ sung language/profile tiếp theo theo cùng quy trình: khám phá nhu cầu, xác định outcome, đánh giá readiness, pilot, đo và promote. Không sao chép nguyên template Go sang mọi workload mà không xác minh contract và nhu cầu.

## Metrics theo dõi adoption và rollout

| Nhóm | Metric | Câu hỏi được trả lời |
| --- | --- | --- |
| Demand | Eligible journeys, demand frequency | Có nhu cầu thực và đủ thường xuyên không? |
| Activation | First successful journey rate | Bao nhiêu consumer hoàn tất lần đầu? |
| Adoption | Active eligible teams/services using capability | Capability có được dùng trong population phù hợp không? |
| Repeat usage | Repeat journey rate | Developer có quay lại dùng khi có nhu cầu tương tự không? |
| Outcome | Time to verified outcome, first-pass success | Journey có tốt hơn không? |
| Experience | Satisfaction, effort, support contacts | Developer cảm nhận và nỗ lực ra sao? |
| Reliability | Workflow failure, retry, recovery, change failure | Journey có đáng tin không? |
| Safety | Policy violation, permission exception, security finding | Guardrail có được giữ không? |
| Operations | Manual fulfillment hours, support load, incident burden | Platform có vận hành được ở quy mô lớn không? |
| Economics | Cost per successful journey, shared resource utilization | Chi phí cho outcome có hợp lý không? |

Metric cần denominator rõ. Ví dụ adoption rate nên là số service đủ điều kiện và thực sự dùng capability chia cho tổng service đủ điều kiện trong kỳ, không chia cho toàn bộ repository nếu nhiều repository không thuộc scope.

## Những lỗi chọn journey và rollout thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chọn công cụ trước nhu cầu | Platform có tính năng nhưng ít người cần | Bắt đầu từ pain point và job-to-be-done |
| Chọn phạm vi quá rộng | Pilot kéo dài, nhiều dependency và khó quy kết kết quả | Giới hạn workload, environment và terminal outcome |
| Chọn thao tác quá nhỏ | Không giải quyết trọn pain của developer | Theo journey tới outcome có giá trị |
| Chọn use case không có evidence | Không thể xác nhận thành công | Xác định source, event và terminal state trước |
| Chỉ chọn team thân thuộc | Kết quả không đại diện | Chọn design partner đa dạng vừa đủ |
| Chấm điểm nhưng bỏ qua hard gate | Rủi ro critical bị che bởi điểm trung bình | Dùng readiness/security gate bắt buộc |
| Đo số lần click | Nhầm activity với adoption | Đo activation, outcome và repeat usage |
| Mở rộng trước khi support sẵn sàng | Ticket và incident tăng nhanh | Promotion gate theo reliability và support capacity |
| Ép mọi workload dùng một golden path | Tạo workaround và giảm niềm tin | Eligibility rõ, profile theo workload |
| Không có fallback | Pilot failure làm gián đoạn công việc | Giữ manual path an toàn trong giai đoạn đầu |
| Chỉ đo speed | Có thể đánh đổi security hoặc reliability | Đặt guardrails trước pilot |
| Không phản hồi feedback | Developer ngừng đóng góp và sử dụng | Close the loop với owner/timeline rõ |
| Coi pilot thành công là GA-ready | Chưa chứng minh support và scale | Beta/GA gate và rollout theo wave |

## Checklist chọn và triển khai hành trình đầu tiên

Trước khi cam kết pilot, platform team nên xác nhận:

- nhu cầu được xác minh qua developer interview/observation và dữ liệu vận hành;
- need, pain, workaround và desired outcome được tách khỏi solution;
- journey có trigger, actor, steps, dependencies, failure paths và terminal state;
- intervention và nhóm developer/workload được mô tả rõ;
- value hypothesis có metric, baseline, target, time window và guardrail;
- candidate journeys được so sánh theo pain, value, reach, verifiability, feasibility và learning value;
- hard gate về security, ownership, recovery và measurement đã đạt;
- outcome có evidence từ source đáng tin, không chỉ từ UI click hoặc request accepted;
- baseline và metric denominator có thể thu thập;
- pilot team có nhu cầu thật, owner và capacity tham gia;
- in-scope/out-of-scope và eligibility được công bố;
- readiness về integration, policy, support, telemetry và rollback được kiểm tra;
- success criteria và rule expand/iterate/pause/stop được đặt trước;
- guardrail bao gồm security, reliability, quality, cost và support load;
- adoption path có discoverability, onboarding, feedback và support;
- rollout wave có promotion gate và capacity phù hợp;
- feedback được gắn với journey/operation và có quy trình close the loop;
- dashboard phân biệt awareness, activation, repeat usage và outcome.

Chọn đúng hành trình đầu tiên giúp IDP chứng minh giá trị bằng một công việc developer thực sự cần hoàn thành. Khi nhu cầu, outcome, baseline và evidence được xác định trước; pilot có phạm vi phù hợp; readiness và guardrails được kiểm tra; rollout được mở rộng theo tín hiệu thực tế, platform team có thể học nhanh, giảm rủi ro và xây dựng niềm tin để đưa các capability tiếp theo tới nhiều developer hơn.
