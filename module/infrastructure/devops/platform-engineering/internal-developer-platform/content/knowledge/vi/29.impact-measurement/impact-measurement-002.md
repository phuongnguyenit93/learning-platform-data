# Theo dõi thời gian từ yêu cầu đến khả năng sử dụng thực tế

Một developer gửi yêu cầu tạo database qua Internal Developer Platform (IDP) lúc 09:00. Portal báo request đã được chấp nhận lúc 09:01, provisioning controller tạo database lúc 09:04, nhưng quyền truy cập chưa được gắn cho workload cho tới 10:20. Đến 10:35, developer mới kết nối được và chạy truy vấn kiểm tra đầu tiên. Nếu dashboard chỉ đo thời gian API trả HTTP 202, platform có thể báo tác vụ hoàn tất sau một phút. Nhưng developer đã chờ 95 phút để có thể sử dụng database.

Đó là khác biệt giữa **request accepted** và **usable outcome**. IDP tạo giá trị khi developer có thể tiếp tục công việc: service đã được tạo và có owner; database có endpoint, identity và quyền truy cập hoạt động; môi trường đã provision; artifact đã deploy và ứng dụng thực sự healthy. Đo thời gian tới trạng thái đó giúp platform team biết trải nghiệm đang bị chậm ở đâu, ai đang chờ ai và thay đổi nào làm giảm thời gian chờ mà vẫn giữ guardrails.

Bài này tập trung vào **time-to-usable**: thời gian từ khi một nhu cầu hợp lệ được gửi qua platform tới khi người dùng có thể sử dụng kết quả theo một tiêu chí được xác minh. Khái niệm liên quan gồm time-to-value, request lead time, provisioning duration, wait time, processing time và task completion time. Chúng có thể cùng hữu ích, nhưng không nên bị trộn thành một con số không rõ điểm bắt đầu và điểm kết thúc.

Một **Internal Developer Platform** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM** khám phá service catalog, template, self-service API, guardrail, vận hành nền tảng và cách đo trải nghiệm nhà phát triển. Bài thuộc chương **Đo hiệu quả**, hướng dẫn định nghĩa, instrument, phân tích và cải thiện thời gian từ yêu cầu tới khả năng sử dụng thực tế.

Các event, endpoint, metric và dữ liệu trong bài là ví dụ kiến trúc. Tổ chức cần điều chỉnh theo loại capability, contract của hệ thống nguồn và chính sách vận hành riêng.

> **Nguyên tắc:** Đồng hồ chỉ dừng khi **kết quả có thể sử dụng được và đã được xác minh**. Ghi rõ start/end event, đo cả thời gian chờ lẫn thời gian xử lý, phân biệt các trạng thái pending/blocked/failed/unknown, và không cải thiện chỉ số bằng cách bỏ qua bước kiểm tra an toàn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt request accepted, provisioned, ready, accessible, usable và value delivered.
2. Định nghĩa time-to-usable theo từng capability của IDP.
3. Chọn start event, end event, observation window và eligibility rules.
4. Tách thời gian xử lý, queue time, approval wait, dependency wait và user action time.
5. Đo toàn bộ journey và từng stage để xác định bottleneck.
6. Phân tích median, p75, p90, p95, tail latency và phân phối thời gian.
7. Xử lý pending, blocked, failed, cancelled, abandoned và right-censored journeys.
8. Thiết kế event schema và correlation IDs để nối request với provisioning/deployment/runtime.
9. Dùng domain events và source of truth thay cho browser click để xác nhận completion.
10. Phân nhóm theo capability, service class, environment, team, region và platform version.
11. Thiết lập SLO/target cho time-to-usable mà vẫn giữ quality/security guardrails.
12. Phát hiện retry, manual intervention, stale status và dữ liệu thiếu làm sai metric.
13. Thiết kế dashboard, bottleneck analysis và vòng lặp cải tiến.
14. Đánh giá thay đổi platform bằng cohort/experiment và tránh kết luận nhân quả quá mức.
15. Xây dựng metric governance, data quality checks và privacy controls.

## 2. Time-to-usable là gì?

**Time-to-usable (TTU)** là khoảng thời gian từ một mốc bắt đầu được định nghĩa trong hành trình yêu cầu tới khi kết quả đạt điều kiện sử dụng thực tế.

\[
TTU = t_{\text{usable}} - t_{\text{request-start}}
\]

Ví dụ:
- Database: từ lúc request hợp lệ được gửi tới lúc connection/authentication test thành công.
- Service creation: từ lúc submit yêu cầu tới lúc repository, catalog ownership và scaffold validation sẵn sàng cho developer.
- Development environment: từ lúc yêu cầu môi trường tới lúc developer đăng nhập, truy cập dependency và chạy smoke test.
- Deployment: từ lúc release request được gửi tới lúc đúng artifact/config được quan sát trên target và application health đạt contract.
- Secret binding: từ lúc yêu cầu binding tới lúc workload identity đọc được secret reference được cấp phép, không phải lúc secret record vừa được tạo.

### 2.1. Usable là kết quả theo capability

Không có một trạng thái Ready chung phù hợp cho mọi tài nguyên. Một database có thể Ready ở control plane nhưng không truy cập được từ workload. Một repository có thể đã tạo nhưng chưa có permission cho team. Một deployment có thể đã sync nhưng application chưa healthy.

Do đó, định nghĩa usable cần nói rõ:
- Ai hoặc workload nào sẽ sử dụng?
- Tài nguyên/capability nào phải hoạt động?
- Điều kiện truy cập, identity và network nào cần đạt?
- Có cần smoke test, connection test hay business check không?
- Nguồn nào có thẩm quyền xác nhận?
- Điều kiện nào bắt buộc và điều kiện nào chỉ là khuyến nghị?

### 2.2. TTU khác thời gian API response

API response có thể chỉ xác nhận request đã được nhận và operation ID đã được tạo. Với workflow bất đồng bộ, request có thể mất vài giây nhưng provisioning kéo dài hàng phút. Đo response latency là metric API; đo TTU là metric trải nghiệm đầu-cuối.

### 2.3. TTU khác time-to-value

Time-to-value có thể rộng hơn TTU. Developer có database usable nhưng chưa tích hợp vào ứng dụng hoặc chưa hoàn thành feature. TTU thường đo khả năng sử dụng một capability cụ thể; time-to-value có thể đo tới kết quả công việc hoặc lợi ích kinh doanh rộng hơn.

### 2.4. TTU không nhất thiết bắt đầu từ click đầu tiên

Một user có thể xem tài liệu, so sánh template và chuẩn bị thông tin trước khi submit request. Chọn mốc bắt đầu phù hợp với câu hỏi:
- Request lead time: lúc submit request hợp lệ.
- Discovery-to-usable: lúc bắt đầu khám phá tới lúc usable.
- Onboarding-to-usable: lúc team được onboard/cấp quyền tới first usable outcome.
- Approval-to-usable: lúc request đã đủ điều kiện và bắt đầu chờ approval tới usable.

Đặt tên metric đúng với khoảng thời gian đang đo.

## 3. Vì sao request accepted không phải usable?

Một workflow tự phục vụ thường có nhiều hệ thống và bất đồng bộ:

~~~mermaid
flowchart LR
    USER["Developer submits request"] --> API["Request accepted"]
    API --> POLICY["Validation / policy"]
    POLICY --> APPROVAL["Approval if required"]
    APPROVAL --> QUEUE["Queue / scheduler"]
    QUEUE --> PROVISION["Provision resource"]
    PROVISION --> BIND["Identity / network / access binding"]
    BIND --> VERIFY["Connectivity / smoke verification"]
    VERIFY --> USABLE["Developer can use capability"]
~~~

Mỗi bước có thể hoàn tất trong hệ thống riêng. Request API trả thành công chỉ nói rằng hệ thống đã nhận intent. Provisioning controller có thể báo Ready trong khi IAM binding còn Pending. Resource có thể accessible từ platform network nhưng không accessible từ workload namespace. Developer có thể chưa nhận được connection details hoặc client configuration.

### 3.1. Các mốc thường bị nhầm

| Mốc | Điều đã xảy ra | Có thể dừng TTU? |
| --- | --- | --- |
| Click submit | User gửi intent từ UI | Không phải lúc nào cũng là start chuẩn |
| Request accepted | API nhận request và trả ID | Không |
| Policy passed | Guardrails tự động đạt | Không |
| Approved | Người có quyền phê duyệt | Không |
| Provisioned | Resource được tạo ở control plane | Chưa chắc |
| Ready | Provider/controller báo sẵn sàng | Chưa chắc |
| Access bound | Identity/network/permission được gắn | Có thể vẫn chưa |
| Verified | Capability test từ consumer context thành công | Thường là bằng chứng usable |
| Developer confirmed | Người dùng xác nhận hoàn thành công việc | Có thể bổ sung, nhưng không phải lúc nào đáng tin/cần thiết |

### 3.2. Hai phía cần cùng nhìn thấy kết quả

Platform có thể xác nhận technical usability qua connection test; developer có thể xác nhận họ nhận được endpoint, hướng dẫn và permission cần thiết. Với một số journey, cần cả hai. Với journey khác, một authoritative verification tự động là đủ.

### 3.3. Không để user confirmation là nguồn duy nhất

Một nút “It works” có thể hữu ích cho feedback, nhưng không thay cho backend evidence. Người dùng có thể quên bấm, hoặc bấm nhầm. Dùng confirmation như tín hiệu bổ sung, và ghi rõ metric nào dựa trên xác nhận người dùng.

## 4. Chọn start event: đồng hồ bắt đầu khi nào?

Start event ảnh hưởng trực tiếp đến TTU. Các lựa chọn phổ biến:

| Start definition | Câu hỏi trả lời | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| First UI interaction | Từ lúc bắt đầu thao tác | Thấy discovery friction | Khó xác định intent thực |
| Form submit | Từ lúc user gửi request | Rõ và dễ instrument | Có thể gồm request không hợp lệ |
| Valid request accepted | Từ lúc request qua validation cơ bản | Có canonical ID | Bỏ qua thời gian sửa form |
| Approval requested | Từ lúc bắt đầu chờ approver | Đo approval path | Không phản ánh toàn journey |
| Onboarding start | Từ lúc user/team được cấp quyền | Đo onboarding | Có thể kéo dài vì chưa có nhu cầu |
| Opportunity identified | Từ lúc có nhu cầu thực | Phù hợp low-frequency tasks | Cần nguồn nhận diện opportunity độc lập |

### 4.1. Khuyến nghị cho request lead time

Với request self-service, một định nghĩa thực dụng là **thời điểm backend chấp nhận một request hợp lệ và tạo canonical request ID**. Tại thời điểm đó:
- Caller đã được xác thực.
- Required fields đã qua schema validation.
- Target/capability được resolve.
- Request có ID và timestamp ổn định.
- Operation có thể theo dõi đến trạng thái cuối.

Nếu muốn đo thời gian người dùng chuẩn bị thông tin, tạo metric riêng từ form start tới submit.

### 4.2. Request bị từ chối ngay từ đầu

Một request không hợp lệ có thể không bắt đầu TTU nếu start event chỉ dành cho valid requests. Nhưng cần đo validation failure rate và time-to-correct separately. Nếu không, những form khó sử dụng biến mất khỏi metric TTU.

### 4.3. Idempotency và duplicate submit

Một user có thể double-click hoặc browser retry. Dùng idempotency key/canonical request identity để không tạo hai journey và hai start timestamps cho cùng một intent. Nếu user tạo hai request khác nhau, ghi riêng.

### 4.4. Start time và timezone

Lưu thời gian UTC với độ chính xác phù hợp, đồng thời giữ occurredAt và ingestedAt. Không trộn local browser clock với server clock nếu clock skew có thể tạo duration âm hoặc sai lệch.

## 5. Chọn end event: khi nào capability thực sự usable?

End event phải phản ánh điều kiện sử dụng theo contract của capability.

| Capability | End condition gợi ý |
| --- | --- |
| Service scaffold | Repository tồn tại, CI bootstrap hợp lệ, owner/catalog metadata được xác nhận |
| Database provisioning | Resource Ready, network/identity binding hợp lệ và connection check từ consumer context pass |
| Object storage | Bucket/container tồn tại, policy/identity binding hợp lệ và authorized read/write probe pass |
| Development environment | Environment Ready, user truy cập được và required bootstrap/smoke check pass |
| Secret binding | Workload identity có thể resolve secret reference theo policy, không lộ plaintext trong analytics |
| Deployment | Target observed digest/config đúng, rollout hoàn tất và application health đạt |
| Service catalog onboarding | Canonical component, owner, repo, support route và required operational metadata hợp lệ |
| API gateway route | Route được publish, auth policy đúng và synthetic request từ client context pass |

### 5.1. Usable contract phải có owner

Mỗi capability definition cần owner xác định:
- Required conditions.
- Verification method.
- Authoritative source.
- Expected freshness.
- Timeout/SLO.
- Failure reason codes.
- Exception/override policy.
- Version của contract.

### 5.2. Ready và usable có thể là hai metric riêng

Giữ cả:
- **Provisioning-to-Ready:** thời gian provider/controller tạo resource.
- **Ready-to-Usable:** thời gian hoàn tất access, integration và verification.
- **Request-to-Usable:** trải nghiệm đầu-cuối.

Cách này giúp platform tìm bottleneck thay vì quy mọi chậm trễ cho provisioning engine.

### 5.3. Không chờ tới production traffic nếu không cần

Một database được yêu cầu cho development có thể usable khi connection test thành công. Không cần đợi ứng dụng phát hành production. Chọn end condition đúng với mục tiêu journey.

### 5.4. Không hạ end condition để cải thiện số

Nếu trước đây end event là connection test, không đổi sang provider Ready chỉ để TTU giảm. Khi thay đổi definition, tạo version mới và giải thích series break.

## 6. Phân biệt các loại thời gian trong journey

Tổng TTU có thể được phân rã thành:

\[
TTU = T_{\text{validation}} + T_{\text{approval}} + T_{\text{queue}} +
T_{\text{provision}} + T_{\text{access}} + T_{\text{verification}}
\]

Đây là phân rã khái niệm. Trong workflow song song, tổng thời gian không nhất thiết bằng tổng duration của mọi stage; một số stage chạy đồng thời hoặc chồng lấn.

| Loại thời gian | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Validation time | Kiểm tra request/schema/policy | 2 giây |
| Approval wait | Chờ approver | 25 phút |
| Queue time | Chờ worker/capacity/scheduler | 8 phút |
| Processing time | Controller/provider thực thi | 12 phút |
| Dependency wait | Chờ IAM/network/registry/provider | 30 phút |
| User action time | User cung cấp input/xác nhận | 5 phút |
| Verification time | Probe/smoke/integration check | 3 phút |
| Rework/retry time | Sửa lỗi và chạy lại | 15 phút |

### 6.1. Wall-clock duration và active processing

Wall-clock duration đo thời gian thực đã trôi qua từ start tới end. Active processing time chỉ đo thời gian hệ thống thực sự làm việc. Developer trải nghiệm wall-clock, nhưng platform cần cả hai để tìm cơ hội tối ưu.

### 6.2. Queue time thường bị bỏ sót

Một provisioning job có thể chỉ chạy 2 phút nhưng chờ worker 20 phút. Nếu chỉ đo controller execution duration, platform sẽ bỏ qua scheduler/capacity bottleneck.

### 6.3. Approval wait cần tách khỏi processing

Approval có thể là control có chủ đích, không phải backend latency. Đo riêng thời gian tới approver được assign, thời gian chờ quyết định và thời gian từ approval tới dispatch.

### 6.4. User wait không đồng nghĩa user delay

Nếu platform yêu cầu user bổ sung thông tin, ghi khoảng chờ input như một stage riêng. Không gán toàn bộ delay cho developer; có thể form chưa giải thích rõ hoặc hệ thống yêu cầu dữ liệu quá muộn.

### 6.5. Parallel stages

Ví dụ tạo database và secret binding có thể chạy song song. End-to-end completion xảy ra khi cả hai đạt. Phân tích critical path và overlap; không cộng duration song song như thể chúng chạy tuần tự.

## 7. Journey model cho một self-service request

Một request có thể đi qua các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Validating
    Validating --> Rejected: Invalid request
    Validating --> AwaitingApproval: Approval required
    Validating --> Queued: Valid and auto-approved
    AwaitingApproval --> Queued: Approved
    AwaitingApproval --> Denied: Rejected
    Queued --> Provisioning
    Provisioning --> BindingAccess
    BindingAccess --> Verifying
    Verifying --> Usable: Contract passed
    Provisioning --> Failed: Terminal error
    BindingAccess --> Failed: Binding failed
    Verifying --> NeedsAttention: Verification failed
    NeedsAttention --> Verifying: Retry / remediation
    Queued --> Cancelled: Cancelled
    Provisioning --> Cancelled: Cancellation supported
    Usable --> [*]
    Rejected --> [*]
    Denied --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

### 7.1. Pending không phải failed

AwaitingApproval hoặc Queued có thể là trạng thái bình thường. Ghi age của state để phát hiện request chờ quá lâu.

### 7.2. Terminal state cần định nghĩa

Usable, Rejected, Denied, Failed và Cancelled có semantics khác nhau. Một request bị Denied vì policy không nên được tính là provisioning failure; nhưng nó vẫn có thể là request chưa đạt giá trị và cần reason breakdown.

### 7.3. Retry và recovery

Một operation có thể failed tạm thời rồi retry thành công. Journey nên giữ nhiều attempt nhưng một kết quả cuối, để TTU bao gồm thời gian rework mà developer thực sự chờ.

### 7.4. Unknown và reconciliation

Nếu event stream mất kết nối, không biết resource đã tạo hay chưa. Trạng thái Unknown không phải Failed hoặc Usable. Query source of truth và reconcile trước khi đóng journey.

## 8. Định nghĩa TTU theo từng cấp độ

Một platform có thể cần nhiều metric thời gian:

| Metric | Start | End | Dùng để |
| --- | --- | --- | --- |
| Request-to-accepted | Submit | Accepted | API validation/response |
| Request-to-approved | Accepted | Approved | Approval process |
| Request-to-provisioned | Accepted | Resource created | Provisioner |
| Request-to-ready | Accepted | Provider Ready | Resource lifecycle |
| Ready-to-accessible | Ready | Access verified | IAM/network integration |
| Request-to-usable | Accepted | Usable contract passed | Developer experience |
| Onboarding-to-first-value | Team onboarded | First usable capability | Activation |
| Change-to-healthy | Release request | Runtime healthy | Delivery experience |
| Support-request-to-resolved | Support ticket | User can continue | Support effectiveness |

Không cần đưa mọi metric lên trang chủ. Chọn một primary TTU theo capability, và dùng các stage metrics để chẩn đoán.

### 8.1. Primary metric và diagnostic metrics

Primary metric phản ánh outcome mà product team cam kết. Diagnostic metrics giải thích vì sao primary metric thay đổi. Ví dụ:
- Primary: database request-to-usable p90.
- Diagnostic: approval wait p90, provision queue p90, provider execution p90, access binding p90, verification p90.

### 8.2. Không gộp các capability khác nhau

Database provisioning và service deployment có stage/target khác nhau. Một số tổng hợp toàn platform có thể gây hiểu lầm. Luôn hiển thị breakdown theo capability/service class.

### 8.3. So sánh trong cùng contract version

Nếu một capability thay đổi điều kiện usable, metric trước/sau không còn cùng nghĩa. Ghi version và có thể chạy song song old/new definition trong giai đoạn chuyển đổi.

## 9. Percentiles và phân phối thời gian

TTU thường lệch phải: nhiều request nhanh nhưng một số request chờ rất lâu. Average dễ che tail.

| Thống kê | Ý nghĩa |
| --- | --- |
| p50 / median | Một nửa journey hoàn tất nhanh hơn hoặc bằng giá trị này |
| p75 | 75% journey hoàn tất trong ngưỡng |
| p90 | Phản ánh trải nghiệm của nhóm chậm hơn |
| p95 | Hữu ích cho tail latency khi volume đủ |
| p99 | Nhạy với outlier; cần sample lớn |
| Mean | Trung bình số học, dễ bị outlier kéo |
| Max | Trường hợp lâu nhất, không ổn định để làm target |

### 9.1. Ví dụ

| Journey | TTU |
| --- | ---: |
| A | 4 phút |
| B | 5 phút |
| C | 6 phút |
| D | 7 phút |
| E | 8 phút |
| F | 10 phút |
| G | 12 phút |
| H | 18 phút |
| I | 35 phút |
| J | 120 phút |

Median là trung vị của mẫu; p90 phản ánh tail lớn hơn nhiều so với median. Một dashboard chỉ hiện average có thể không chỉ ra nhóm developer phải chờ hai giờ.

### 9.2. Percentile cần sample size

p99 trên 12 request không có nhiều ý nghĩa. Hiển thị sample count, confidence/uncertainty và observation window. Khi volume thấp, dùng median/p90 theo kỳ dài hơn hoặc báo raw distribution.

### 9.3. Không average các percentile

Không lấy p90 của từng team rồi average để tạo p90 toàn platform. Cần tính percentile trên population/journey records đã chọn. Nếu muốn tổng hợp, query raw durations hoặc phân phối/histogram hợp lệ.

### 9.4. Histogram buckets

Bucket có thể được chọn theo SLA/workflow, ví dụ:
- <= 1 phút.
- 1–5 phút.
- 5–15 phút.
- 15–30 phút.
- 30–60 phút.
- > 60 phút.

Bucket cần giữ đủ chi tiết ở vùng quan trọng và không đổi liên tục khiến trend khó so sánh.

## 10. Cohort và segmentation cho TTU

Thời gian tới usable khác nhau theo:

- Capability: service create, database, object storage, deployment.
- Service class: stateless API, worker, stateful workload.
- Environment: development, staging, production.
- Risk class: standard, sensitive, critical.
- Approval path: auto-approved, single approval, multiple approvals.
- Team maturity: mới onboard, mature, migrating.
- Region/cluster/provider.
- Template/golden path version.
- Platform release/version.
- Request size/complexity.
- Business hours/change window.

### 10.1. So sánh cùng điều kiện

Nếu team A chỉ tạo database development còn team B tạo production database có approval và data controls, so TTU trực tiếp sẽ không công bằng. Phân tầng hoặc điều chỉnh theo request class.

### 10.2. Cohort theo platform version

Theo dõi TTU trước và sau khi ra mắt template/provisioner mới. Nhưng phải ghi thêm service class, region, team maturity và workload mix để tránh attribution sai.

### 10.3. Team-level view

Báo p50/p90 và volume theo team để tìm friction, nhưng đặt minimum group size và tránh dùng số liệu làm leaderboard cá nhân. Mục tiêu là hỗ trợ team và platform cải thiện.

### 10.4. Workload mix

Nếu tháng này nhiều request đơn giản hơn, p90 tổng có thể giảm dù từng capability không cải thiện. Luôn đọc metric theo mix và breakdown.

## 11. Pending, blocked, failed và censored journeys

Một lỗi phổ biến là chỉ tính những request đã hoàn tất. Khi đó request đang chờ lâu biến mất khỏi mẫu số và TTU có vẻ tốt hơn thực tế.

| State | Cách xử lý trong phân tích |
| --- | --- |
| Usable | Có duration hoàn chỉnh |
| Pending/Queued | Chưa có duration cuối; theo dõi age |
| Blocked/Approval pending | Theo dõi blocked age và resolution |
| Failed | Ghi time-to-failure và failure reason |
| Cancelled | Ghi cancellation reason; phân biệt user/system |
| Abandoned | Chỉ xác định sau timeout đã công bố |
| Unknown | Reconcile; không tự gán success/failure |
| Right-censored | Journey chưa kết thúc tại thời điểm snapshot |

### 11.1. Right-censoring

Nếu request bắt đầu 10 phút trước khi dashboard chụp dữ liệu và vẫn pending, ta biết TTU lớn hơn 10 phút nhưng chưa biết giá trị cuối. Không bỏ nó khỏi mọi báo cáo. Có thể dùng survival analysis/time-to-event hoặc báo pending age cùng completed-only TTU.

### 11.2. Completed-only bias

Chỉ tính TTU của completed journeys có thể làm hệ thống chậm trông nhanh nếu những request lâu nhất vẫn chưa hoàn tất. Báo đồng thời:
- Completed TTU distribution.
- Pending count/age.
- Failure/cancel/deny rates.
- Time-to-resolution.
- Cohort maturity.

### 11.3. Approval denied

Một request bị denied có thể không có end event usable. Đừng gán TTU bằng thời gian tới denial rồi gọi là TTU thành công. Đo time-to-decision riêng và giữ denied outcome.

### 11.4. Abandonment

Một request không có event mới không tự động có nghĩa user bỏ cuộc. Có thể webhook bị mất hoặc operation còn chạy. Chỉ đánh Abandoned sau timeout, reconciliation và rule được định nghĩa.

## 12. Stage timing: xác định bottleneck ở đâu

Một journey có thể có các stage:

1. Request validation.
2. Policy evaluation.
3. Human approval.
4. Queue/scheduling.
5. Provider provisioning.
6. Identity/permission binding.
7. Network/DNS/secret integration.
8. Verification.
9. User notification/handoff.

### 12.1. Stage duration

Với mỗi stage, lưu:
- enteredAt.
- exitedAt.
- owner/system.
- outcome/reason.
- attempt number.
- correlation/operation reference.

Stage duration là exitedAt trừ enteredAt. Cần xử lý stage song song và stage bị reopen.

### 12.2. Critical path

Nếu provisioning và DNS binding chạy song song, TTU bị chi phối bởi stage kết thúc muộn hơn. Tổng stage durations có thể lớn hơn wall-clock TTU. Dùng dependency graph để tìm critical path.

### 12.3. Stage ownership

Gắn stage với team/system owner để biết ai có thể cải thiện. Không gán toàn bộ TTU cho platform team nếu phần lớn là approval wait do một business workflow; nhưng platform vẫn có thể cải thiện visibility và routing.

### 12.4. Queue vs service time

Một worker xử lý job trong 30 giây nhưng queue chờ 18 phút là scheduler/capacity issue. Một job chạy 18 phút nhưng không queue là provider/API execution issue. Hai cách khắc phục khác nhau.

## 13. Ví dụ phân rã thời gian database provisioning

Giả sử một request database có các mốc:

| Stage | Start | End | Duration |
| --- | --- | --- | ---: |
| Request validation | 09:00 | 09:01 | 1 phút |
| Policy/approval | 09:01 | 09:26 | 25 phút |
| Queue wait | 09:26 | 09:34 | 8 phút |
| Database provision | 09:34 | 09:46 | 12 phút |
| Identity/network binding | 09:46 | 10:20 | 34 phút |
| Connection verification | 10:20 | 10:23 | 3 phút |
| Handoff/notification | 10:23 | 10:35 | 12 phút |

Request-to-usable = 95 phút. Trong đó access binding chiếm 34 phút; approval chiếm 25 phút; handoff/notification chiếm 12 phút. Tối ưu provider provisioning từ 12 xuống 6 phút chỉ tiết kiệm 6 phút, trong khi cải thiện binding và handoff có thể giảm nhiều hơn.

### 13.1. Không kết luận từ một request

Một ví dụ đơn lẻ chỉ minh họa cách phân rã. Cần nhiều journey và phân phối theo stage để xác định bottleneck phổ biến, tail và nguyên nhân.

### 13.2. Overlap cần ghi rõ

Bảng trên giả định các stage nối tiếp. Nếu identity binding chạy song song với provisioning, không cộng cả hai duration để suy ra wall-clock. Lưu dependency/parent-child span.

### 13.3. Stage time và user-perceived time

Notification/handoff có thể không ảnh hưởng technical usability nếu developer đã nhận được endpoint qua portal. Nhưng nếu họ không biết resource đã sẵn sàng, đó là usability/handoff delay. Định nghĩa end condition và communication event phù hợp.

## 14. SLO cho time-to-usable

Một SLO có thể định nghĩa tỷ lệ request đạt usable trong một ngưỡng thời gian:

\[
\text{TTU SLO compliance} =
\frac{\text{Eligible requests usable within target}}
{\text{Eligible requests in observation cohort}}
\times 100\%
\]

Ví dụ mục tiêu minh họa:
- 90% standard development database requests usable trong 15 phút.
- 90% service scaffold requests usable trong 5 phút.
- 90% staging deployments usable trong 10 phút.

Đây không phải benchmark phổ quát. Mục tiêu phải dựa baseline, user need, dependency capability và risk class.

### 14.1. SLO không chỉ là p90

Có thể đặt p90 <= target, nhưng percentile có thể dao động khi volume thấp. Một SLI dạng good events / eligible events trong rolling window thường dễ gắn với error budget hơn.

### 14.2. Chọn population

SLO cần nêu:
- Capability và service class.
- Environment/risk class.
- Eligible requests.
- Start/end contract.
- Treatment của cancelled/denied/unknown.
- Observation window.
- Exclusions có lý do.

Không loại mọi request chậm hoặc fail vì policy/approval; nếu có exclusion, phải công bố và đo riêng.

### 14.3. Error budget cho latency

Nếu mục tiêu là 90% requests dưới 15 phút, 10% còn lại là budget cho slow requests trong window. Khi budget bị tiêu thụ nhanh, ưu tiên reliability/performance work thay vì thêm feature.

### 14.4. Không khuyến khích bỏ guardrails

Không giảm approval, security scan hoặc access verification chỉ để TTU đạt target. Phân biệt:
- Control time cần thiết.
- Waste/avoidable queue.
- Rework do form/validation kém.
- Dependency outage.
- Policy friction không rõ ràng.

Tối ưu luồng, song song hóa và minh bạch trạng thái trước khi đề xuất nới control.

## 15. Time-to-usable và service class

Một policy hợp lý có thể dùng target khác nhau theo loại request:

| Service/request class | Ví dụ target minh họa | Điều cần giữ |
| --- | --- | --- |
| Standard dev resource | p90 15 phút | Quota, identity, network |
| Standard staging deploy | p90 10 phút | Artifact/policy/health |
| Production deployment | Theo release/change SLO riêng | Approval, evidence, change window |
| Sensitive data resource | Theo security/data workflow | Data owner, residency, audit |
| Stateful database | Theo size/backup/HA tier | Data safety, access verification |
| Emergency recovery | Theo incident objective | Break-glass governance và audit |

### 15.1. Đừng so sánh target sai risk

Production request có approval và security checks có thể mất lâu hơn staging. Cải thiện cần giảm thao tác chờ không cần thiết, không bỏ control bắt buộc.

### 15.2. Complexity bands

Database nhỏ và database lớn có thời gian provisioning khác nhau. Có thể phân band theo resource size/HA/region, miễn tiêu chí khách quan và không do caller tự chọn để né metric.

### 15.3. Business hours và change windows

Một request production gửi ngoài change window có thể chờ tới cửa sổ tiếp theo. Ghi calendar wait riêng. TTU wall-clock vẫn phản ánh trải nghiệm; business-hours duration có thể là metric chẩn đoán bổ sung.

## 16. Event instrumentation: ghi mốc thời gian từ nguồn có thẩm quyền

Để đo TTU, cần event lifecycle nhất quán:

| Event | Source gợi ý | Timestamp |
| --- | --- | --- |
| request.accepted | IDP API | acceptedAt |
| request.validated | Policy/validation service | validatedAt |
| approval.requested | Approval service | approvalRequestedAt |
| approval.decided | Approval authority | decidedAt |
| operation.queued | Scheduler | queuedAt |
| provisioning.started | Controller | startedAt |
| resource.provisioned | Provider/controller | provisionedAt |
| access.binding.ready | IAM/network adapter | bindingReadyAt |
| capability.verification.passed | Verification service | verifiedAt |
| capability.usable | Domain orchestrator | usableAt |
| user.notified | Notification service | notifiedAt |

### 16.1. Domain events ưu tiên

Completion event phải đến từ orchestrator/domain service sau khi kiểm tra required conditions. Browser click hoặc toast notification không chứng minh capability usable.

### 16.2. Event envelope minh họa

~~~json
{
  "eventId": "evt-db-001",
  "eventName": "capability.usable",
  "schemaVersion": 1,
  "occurredAt": "2026-12-01T10:23:00Z",
  "ingestedAt": "2026-12-01T10:23:02Z",
  "source": "idp-resource-orchestrator",
  "requestId": "req-db-42",
  "journeyId": "jny-db-42",
  "operationId": "op-provision-42",
  "capability": "managed-database",
  "beneficiaryTeamId": "team-rentals",
  "serviceClass": "standard-dev",
  "environmentClass": "development",
  "outcome": {
    "status": "usable",
    "verificationRef": "verification-db-42"
  }
}
~~~

Không đưa connection string, secret, customer data hoặc raw query vào analytics event.

### 16.3. Timestamp semantics

Ghi rõ event occurredAt (lúc xảy ra), ingestedAt (lúc analytics nhận) và recordedAt (lúc source lưu nếu khác). Không dùng ingestion time làm start/end nếu pipeline event có delay.

### 16.4. Correlation IDs

Giữ requestId xuyên suốt:
- Parent request.
- Approval workflow.
- Provisioning operation.
- IAM/network binding.
- Verification.
- Notification.

Có thể có child operation IDs cho từng adapter. Không tạo journey mới ở mỗi hệ thống.

## 17. Data model để tính TTU

Một fact table theo request có thể chứa:

~~~yaml
apiVersion: analytics.idp.example/v1
kind: RequestJourneyFact
metadata:
  id: req-db-42
spec:
  capability: managed-database
  beneficiaryTeamId: team-rentals
  componentRef: component:org-rental/booking-api
  serviceClass: standard-dev
  environmentClass: development
  contractVersion: database-usable-v2
  timestamps:
    acceptedAt: "2026-12-01T09:00:00Z"
    approvedAt: "2026-12-01T09:26:00Z"
    queuedAt: "2026-12-01T09:26:00Z"
    provisionedAt: "2026-12-01T09:46:00Z"
    accessReadyAt: "2026-12-01T10:20:00Z"
    usableAt: "2026-12-01T10:23:00Z"
  status:
    terminal: usable
    attemptCount: 1
~~~

### 17.1. Một row cho một journey

Journey fact có grain một request/journey. Stage fact có thể có nhiều rows cho mỗi stage/attempt. Đừng join raw event tables mà không deduplicate, vì nhiều event sẽ nhân bản journey count.

### 17.2. Effective-dated dimensions

Team ownership, eligibility, service class và environment mapping có thể đổi. Dùng effective dates hoặc snapshots để lịch sử giữ đúng bối cảnh tại thời điểm request.

### 17.3. Stage fact

Lưu stage name, attempt, enteredAt, exitedAt, outcome, owner, dependency và parent operation. Hỗ trợ parallel stage bằng dependency graph hoặc span relationships.

### 17.4. Contract version

Nếu định nghĩa usable đổi, lưu contractVersion trên từng journey. So sánh TTU giữa các version chỉ khi end conditions tương đương hoặc đã chuẩn hóa.

## 18. Tính TTU và stage duration trong analytics

Pseudo SQL minh họa:

~~~sql
SELECT
  capability,
  service_class,
  PERCENTILE_CONT(0.50) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (usable_at - accepted_at))
  ) AS p50_seconds,
  PERCENTILE_CONT(0.90) WITHIN GROUP (
    ORDER BY EXTRACT(EPOCH FROM (usable_at - accepted_at))
  ) AS p90_seconds,
  COUNT(*) AS completed_journeys
FROM request_journey_fact
WHERE terminal_status = 'usable'
  AND accepted_at >= :window_start
  AND accepted_at < :window_end
  AND contract_version = 'database-usable-v2'
GROUP BY capability, service_class;
~~~

Cú pháp percentile khác nhau giữa warehouse engines; đây là SQL tham khảo.

### 18.1. Completed cohort và pending cohort

Query trên chỉ tính completed journeys. Dashboard phải hiển thị pending count/age và failure states cùng kỳ. Nếu không, TTU giảm giả khi các request chậm chưa hoàn tất.

### 18.2. Chọn cohort theo start time

Để trả lời “những request bắt đầu trong tháng này mất bao lâu”, lọc theo acceptedAt. Nếu lọc theo usableAt, các request bắt đầu tháng trước nhưng hoàn tất tháng này sẽ làm cohort khác đi. Hai câu hỏi đều hợp lệ nhưng cần ghi rõ.

### 18.3. Calendar time và business time

Wall-clock dùng timestamp elapsed. Business-time cần calendar/timezone/holiday rules. Đừng trộn hai cách tính trong cùng metric.

### 18.4. Stage overlap

Không tính tổng stage duration như TTU khi có parallelism. TTU là end-start; stage durations dùng để chẩn đoán. Nếu muốn critical path, tính theo dependency graph.

## 19. Retries, rework và manual intervention

TTU nên phản ánh thời gian developer thực sự phải chờ, kể cả retry/rework trong cùng journey.

### 19.1. Retry semantics

- Retry cùng request do transient error: cùng journey, attempt mới.
- User sửa input và resubmit: tùy contract, có thể là attempt trong journey hoặc request mới.
- Request bị hủy rồi tạo request khác: thường là journey mới, có link tới journey cũ.
- Provider tự retry nội bộ: vẫn thuộc operation, nhưng cần ghi attempt để phân tích.

### 19.2. Không reset đồng hồ để làm đẹp số

Nếu provisioning fail 20 phút, developer sửa binding và retry thêm 15 phút, TTU không nên chỉ tính 15 phút của attempt cuối. Giữ original start và total elapsed; có thể báo retry-adjusted processing riêng.

### 19.3. Manual intervention

Ghi khi operator:
- Thực hiện thao tác thay developer.
- Sửa resource bằng tay.
- Cấp quyền ngoài workflow.
- Chạy script khắc phục.
- Can thiệp trực tiếp vào backend state.

Manual intervention có thể giúp user đạt usable, nhưng journey đó không phải fully self-service. Báo cả TTU và assisted journey rate.

### 19.4. User input wait

Nếu cần user cung cấp thông tin, ghi state AwaitingUserInput, thời điểm request input và response. Đo user wait để tìm form/doc friction, nhưng không dùng để đổ lỗi. Có thể báo gross TTU và platform-controlled TTU song song.

## 20. Notifications và handoff cũng ảnh hưởng usability

Một resource đã usable nhưng developer không biết thì công việc chưa tiếp tục được. Cần phân biệt:
- **Technical usable:** verification pass.
- **User informed:** notification/handoff đã tới.
- **User acknowledged:** user xác nhận nhận thông tin (nếu cần).
- **Task resumed:** downstream work bắt đầu (nếu instrument hợp lý).

### 20.1. Technical TTU và perceived TTU

Technical TTU dừng tại capability verification. Perceived TTU có thể dừng khi user nhận thông báo/connection details và có thể bắt đầu công việc. Có thể đo cả hai để tìm notification gap.

### 20.2. Notification delivery không phải user awareness

Email sent không đồng nghĩa developer đã đọc. Tránh dùng open tracking xâm phạm privacy; ưu tiên portal inbox/notification state hoặc user feedback phù hợp.

### 20.3. Đừng kéo end point quá xa

Không nên lấy “feature của developer được phát hành tới khách hàng” làm end event cho mọi database request. Đó là time-to-business-value rộng hơn. Chọn endpoint mà IDP có thể tác động và xác minh.

## 21. Bottleneck analysis: từ metric tới nguyên nhân

Khi TTU tăng, điều tra theo thứ tự:

1. Thay đổi start/end contract hoặc eligible population?
2. Event ingestion lag hoặc missing events?
3. Request mix thay đổi (size, region, risk class)?
4. Queue time tăng do capacity/scheduler?
5. Approval wait tăng do owner routing/SLA?
6. Provider execution chậm do API/quota?
7. IAM/network binding có lỗi hoặc chờ đồng bộ?
8. Verification flake/retry tăng?
9. Notification/handoff bị chậm?
10. Manual intervention hoặc rework tăng?

### 21.1. Pareto theo stage/reason

Xếp hạng tổng delay theo stage và reason code. Một stage có median thấp nhưng p90 rất cao có thể là vấn đề tail. Xem cả volume và duration contribution.

### 21.2. Queue depth và capacity

Đối chiếu queue wait với queue depth, worker utilization, concurrency, rate limits và provider throttling. Không tăng concurrency nếu downstream quota/capacity không cho phép.

### 21.3. Approval routing

Đo time-to-assign, time-to-first-view, time-to-decision và approver load. Có thể cải thiện bằng owner mapping, delegation, notifications hoặc risk-based automation đã được policy chấp thuận.

### 21.4. IAM/network integration

Nếu resource provision nhanh nhưng binding chậm, xem propagation delay, policy evaluation, controller reconciliation và dependency API. Có thể parallelize khi dependency graph cho phép.

### 21.5. Verification flakiness

Probe timeout/retry có thể làm TTU tăng dù resource đã usable. Kiểm tra false negative, test environment, network path và verification contract. Không bỏ verification chỉ để giảm duration.

## 22. Dashboard TTU cho platform product và operator

Một dashboard nên có các khu vực:

### 22.1. Outcome overview

- Request-to-usable p50/p90/p95.
- % usable within target.
- Completed/pending/blocked/failed/unknown counts.
- Sample size và freshness.
- Breakdown theo capability/service class/environment.

### 22.2. Stage breakdown

- Approval wait.
- Queue wait.
- Provision execution.
- Access binding.
- Verification.
- Notification/handoff.
- Retry/rework/manual intervention.

### 22.3. Tail and ageing

- Pending requests theo age buckets.
- p90/p95 trend.
- Longest active journeys.
- Stale/unknown operations.
- Requests gần vượt SLO.

### 22.4. Segmentation

- Team/capability/service class.
- Region/provider.
- Template/platform version.
- Risk/approval path.
- Resource size/complexity.

### 22.5. Guardrails

- Policy violations/bypass.
- Failed verification.
- Access misconfiguration.
- Production incidents.
- Data quality/freshness.
- Manual override.
- Developer satisfaction.

### 22.6. Ví dụ dashboard summary

| Metric | Kỳ này | Kỳ trước | Diễn giải |
| --- | ---: | ---: | --- |
| Database request-to-usable p50 | 11 phút | 13 phút | Median cải thiện |
| Database request-to-usable p90 | 52 phút | 41 phút | Tail xấu đi |
| Usable within 15 min | 72% | 78% | SLO compliance giảm |
| Approval wait p90 | 26 phút | 18 phút | Approver bottleneck |
| Provision queue p90 | 9 phút | 8 phút | Tương đối ổn định |
| Access binding p90 | 31 phút | 17 phút | Integration regression |
| Verification failure rate | 3,1% | 2,8% | Tăng nhẹ |
| Pending over 1 hour | 14 | 6 | Cần xử lý backlog |
| Manual assistance rate | 8% | 11% | Ít thao tác hộ hơn |
| Unknown/stale status | 2,4% | 1,2% | Data reliability concern |

Số liệu minh họa. p50 có thể cải thiện trong khi p90 xấu đi; cần đọc cả distribution.

## 23. Đặt target và cải thiện TTU an toàn

### 23.1. Baseline trước target

Thu thập đủ volume và phân loại request. Kiểm tra event quality, sample size, contract version và request mix. Target phải phản ánh nhu cầu developer và khả năng dependency.

### 23.2. Cải thiện theo bottleneck

| Bottleneck | Hướng cải thiện có thể cân nhắc |
| --- | --- |
| Form validation/rework | Schema validation sớm, defaults có kiểm soát, clearer errors |
| Approval wait | Ownership routing, delegated approvers, policy-based auto-approval |
| Queue wait | Capacity planning, worker scaling, fair scheduling |
| Provider execution | API batching, resource profiles, provider quota review |
| Access binding | Parallel orchestration, event-driven reconciliation |
| Verification | Reliable probes, test isolation, clear contract |
| Notification | Portal progress timeline, reliable handoff |
| Manual work | API coverage, automation, runbooks, capability maturity |

### 23.3. Parallelization có giới hạn

Chạy provisioning và access binding song song có thể giảm critical path, nhưng nếu binding cần resource ID thì không thể. Vẽ dependency graph trước khi tối ưu.

### 23.4. Self-service automation

Tự động hóa approval hoặc policy chỉ khi risk model cho phép. Không biến security review thành auto-allow để đạt TTU. Tối ưu routing, evidence gathering và decision clarity trước.

### 23.5. Error budget và reliability

Nếu TTU SLO bị vi phạm do provider outage, ưu tiên reliability. Nếu chỉ do user input thiếu, cải thiện schema/help text. Nếu do policy wait hợp lệ, xem routing/expectation và không gọi đó là platform failure.

## 24. Experimentation và đánh giá cải tiến

Một thay đổi platform nên có hypothesis cụ thể.

Ví dụ: “Tự động resolve team owner và hiển thị approver ngay khi request được accepted sẽ giảm approval wait p90 từ 26 xuống 15 phút, không làm tăng unauthorized approval hoặc policy violation.”

### 24.1. Chọn primary metric

- Request-to-usable p90.
- Approval wait p90.
- % usable within target.
- Time-to-unblock.
- Manual assistance rate.

### 24.2. Guardrail metrics

- Unauthorized action/approval.
- Policy bypass.
- Resource misconfiguration.
- Verification failure.
- Incident rate.
- Data loss/security finding.

### 24.3. Experiment unit

Nếu team chia sẻ template/workflow, randomize theo team hoặc staged rollout. Nếu chỉ thay notification UI, có thể thử theo cohort người dùng, nhưng tránh contamination.

### 24.4. Before/after và confounders

Theo dõi request volume, service class, region, resource size, change windows, platform version và provider incidents. Ghi rõ những yếu tố không kiểm soát được.

### 24.5. Practical significance

Giảm median 30 giây có thể không có ý nghĩa với journey 2 giờ; giảm p90 20 phút có thể rất có giá trị. Chọn mức cải thiện gắn với developer task và operational cost.

## 25. Privacy và responsible measurement

Time-to-usable có thể tiết lộ thời điểm làm việc, team activity và operational behavior. Chỉ thu thập dữ liệu cần thiết.

### 25.1. Data minimization

Event analytics thường chỉ cần:
- Pseudonymous actor hoặc principal type.
- Team/component context theo scope.
- Capability/service class.
- Request/journey/operation IDs.
- Timestamps/stage/outcome/reason.
- Platform/template/contract version.

Không ghi:
- Secret values/tokens.
- Database connection strings.
- Raw customer payload.
- Source code hoặc command output không cần thiết.
- Personal location hoặc dữ liệu cá nhân không liên quan.
- Keystrokes/screen recordings.

### 25.2. Aggregate by default

Dashboard sản phẩm nên hiển thị theo capability/team/service class với minimum group size. Không dùng TTU để xếp hạng năng suất cá nhân.

### 25.3. Purpose and access

Nêu rõ mục đích analytics là cải thiện self-service journey và reliability. Raw event access cần role, purpose và audit. Mapping pseudonymous ID sang identity thật nên ở hệ thống identity có kiểm soát.

### 25.4. Retention

Raw request timing, aggregated metrics và security audit có retention khác nhau. Định nghĩa TTL, deletion/aggregation strategy và legal requirements.

## 26. Data quality: đảm bảo đồng hồ chính xác

Các kiểm tra quan trọng:

- Start/end events tồn tại và đúng semantics.
- Event IDs unique/deduplicated.
- occurredAt và ingestedAt được phân biệt.
- Clock skew/negative durations.
- Request ID được giữ qua mọi adapter.
- End event phát từ authoritative source.
- Stage transition hợp lệ.
- Duplicate/retry được phân biệt.
- Pending/unknown không bị loại khỏi denominator.
- Completion contract version được lưu.
- Eligibility/request mix được snapshot.
- Event counts reconcile với source systems.
- Dashboard freshness và late event correction hiển thị rõ.

### 26.1. Clock skew

Dùng server-side timestamps và đồng bộ clock ở các hệ thống. Nếu nguồn không đồng bộ, không tính duration cross-system bằng timestamp thiếu tin cậy; dùng orchestrator transition times hoặc clock correction có kiểm soát.

### 26.2. Missing end event

Nếu source báo resource Ready nhưng event usable bị thiếu, reconcile từ authoritative state. Đừng tự lấy ingestion timestamp làm end time.

### 26.3. Late event

Một event completion đến sau khi dashboard đã đánh Abandoned cần được reconcile theo occurredAt và contract. Giữ history của correction để metric audit được.

### 26.4. Negative hoặc implausible duration

Kiểm tra event order, timezone, clock skew, duplicate request và bad correlation. Không clamp mọi duration âm về 0 mà không ghi data quality issue.

## 27. Runbooks khi TTU vượt ngưỡng

### 27.1. Request chờ quá lâu ở approval

1. Xác định request age và approver role.
2. Kiểm tra owner resolution/delegation.
3. Xem change window và policy requirements.
4. Notify/escalate theo SLA.
5. Không tự bỏ approval gate.
6. Ghi reason và time-to-decision.

### 27.2. Provisioning queue tăng

1. Kiểm tra queue depth/age và worker utilization.
2. Xem provider throttling/quota.
3. Phân loại request size/priority.
4. Kiểm tra retry storm/poison jobs.
5. Scale worker nếu downstream capacity cho phép.
6. Theo dõi queue p90 và error rate.

### 27.3. Resource Ready nhưng chưa usable

1. Kiểm tra identity binding.
2. Kiểm tra network/DNS/route.
3. Kiểm tra secret reference/permission.
4. Chạy verification từ consumer context.
5. Xác định owner của adapter/dependency.
6. Chỉ phát usable event sau khi contract đạt.

### 27.4. Dashboard TTU giảm bất thường

1. Kiểm tra start/end contract có đổi không.
2. Kiểm tra event loss/ingestion lag.
3. So sánh completed, pending và unknown.
4. Xem request mix và eligibility snapshot.
5. Reconcile với source-of-truth.
6. Nếu do data issue, annotate/hold metric thay vì báo improvement.

### 27.5. p50 tốt lên nhưng p90 xấu đi

1. Segment theo capability/team/region/risk.
2. Xem queue/approval/access binding tail.
3. Kiểm tra resource complexity và traffic mix.
4. Xem retry/manual intervention.
5. Xác định cohort mới hoặc dependency regression.
6. Ưu tiên bottleneck ảnh hưởng nhiều user và tail.

## 28. Anti-pattern phổ biến

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Dừng đồng hồ khi API trả 202 | Báo nhanh giả | End ở usable contract |
| Dùng provider Ready làm usable cho mọi resource | Bỏ qua access/integration | Capability-specific verification |
| Chỉ đo completed requests | Slow pending biến mất | Pending age/censoring |
| Chỉ dùng average | Che tail | p50/p90/p95 + distribution |
| Average p90 của từng team | Percentile tổng sai | Tính từ raw population |
| Reset timer mỗi retry | TTU thấp giả | Giữ original journey start |
| Không tách queue và processing | Sai bottleneck | Stage timing |
| Cộng stage song song như tuần tự | Duration sai | Critical path/dependency graph |
| Dùng browser click làm completion | False success | Backend authority |
| Dùng ingestion time làm occurrence | Event lag bị tính vào TTU | Preserve source timestamps |
| Gộp production và staging | So sánh không công bằng | Segment by environment/risk |
| Bỏ approval để đạt target | Guardrail suy yếu | Tối ưu routing/automation có policy |
| Không ghi manual intervention | Self-service rate giả | Assisted journey events |
| Coi Unknown là Failed hoặc Success | Metric sai | Reconcile and report separately |
| Chọn window quá ngắn | False timeout | Workflow-specific observation |
| Đổi end condition âm thầm | Mất comparability | Contract/metric versioning |
| Không snapshot eligibility | Denominator thay đổi lịch sử | Effective-dated population |
| Chỉ tối ưu median | Tail vẫn tệ | p90/p95 and ageing |
| Không tính notification/handoff | User chưa biết kết quả | Technical vs perceived TTU |
| Dashboard thiếu freshness | Quyết định trên dữ liệu cũ | Show data timestamp/quality |
| Đo từng user để xếp hạng | Privacy/trust harm | Aggregate product analytics |
| Không có owner cho stage | Bottleneck không được xử lý | Stage ownership/action loop |

## 29. Bài thực hành: đo TTU cho database self-service

**Bối cảnh:** Rental App có capability database self-service cho developer. Trong một tuần có 100 request hợp lệ. Có 82 request đạt usable verification; 8 đang pending, 5 bị denied theo policy, 3 failed và 2 cancelled. Trong 82 completed requests:
- Request-to-accepted: start timestamp.
- Approval wait p90: 24 phút.
- Queue wait p90: 10 phút.
- Provider provisioning p90: 14 phút.
- Access binding p90: 28 phút.
- Verification p90: 4 phút.
- Request-to-usable p50: 12 phút.
- Request-to-usable p90: 58 phút.

Một số request được provision Ready trong 10 phút nhưng mất thêm 40 phút để IAM/network binding hoàn tất.

### 29.1. Nhiệm vụ A — Metric contract

1. Định nghĩa start event và end event cho database TTU.
2. Phân biệt request-to-ready và request-to-usable.
3. Xác định eligible population và outcome breakdown.
4. Quy định cách xử lý denied, failed, cancelled, pending và unknown.
5. Định nghĩa contract version và verification authority.

### 29.2. Nhiệm vụ B — Phân tích bottleneck

1. Giải thích vì sao provider provisioning p90 14 phút không phải bottleneck duy nhất.
2. Xác định access binding và approval có thể ảnh hưởng tail thế nào.
3. Kiểm tra stage durations có overlap không trước khi cộng.
4. Đề xuất ba thay đổi có thể giảm TTU mà không bỏ guardrails.
5. Đề xuất cách theo dõi pending > 1 giờ.

### 29.3. Nhiệm vụ C — Instrumentation

1. Thiết kế event envelope có requestId, operationId, stage, occurredAt và source.
2. Xác định event nào do IDP API, scheduler, provider, IAM adapter và verifier phát.
3. Thiết kế reconciliation khi usable event bị mất.
4. Xử lý duplicate/retry và clock skew.
5. Tách technical usable khỏi user notified.

### 29.4. Nhiệm vụ D — SLO và dashboard

1. Đề xuất SLO target dựa baseline, không tự nhận là chuẩn chung.
2. Chọn primary TTU metric và diagnostic metrics.
3. Chọn p50/p90/p95 phù hợp sample size.
4. Định nghĩa guardrails về policy, access correctness và verification.
5. Viết hypothesis cải thiện access binding p90.
6. Đề xuất privacy-safe segmentation.

### 29.5. Đáp án định hướng

**Start:** backend accepted event của request hợp lệ, có canonical request ID. **End:** verifier xác nhận database reachable từ consumer context với identity/network contract đúng. **Request-to-ready:** dừng tại provider Ready; **request-to-usable:** dừng sau access binding và verification.

Outcome breakdown phải giữ đủ 82 usable, 8 pending, 5 denied, 3 failed, 2 cancelled. TTU p50/p90 chỉ mô tả 82 completed; dashboard vẫn phải hiển thị pending age và terminal outcome rates. Không gọi denied là provisioning failure.

Access binding p90 28 phút cao hơn provider execution p90 14 phút, là một hướng điều tra đáng ưu tiên. Tuy nhiên không cộng các p90 để suy ra TTU p90 vì percentile của stage không nhất thiết xảy ra trên cùng request và stages có thể overlap. Cần phân tích per-journey spans/critical path.

Một SLO minh họa có thể là tỷ lệ standard development database requests usable trong 30 phút, nhưng phải xác nhận bằng baseline và nhu cầu developer. Guardrails gồm unauthorized binding, policy bypass, failed connection verification và security incidents. Improvement hypothesis có thể là event-driven binding và parallelization khi dependency cho phép; kiểm tra access correctness trước khi công bố usable.

## 30. Câu hỏi tự kiểm tra

**Câu 1.** Request API trả HTTP 202 có nghĩa resource usable?  
**Đáp án:** Không. Nó chỉ xác nhận request được nhận.

**Câu 2.** TTU nên dừng khi provider báo Ready?  
**Đáp án:** Chỉ khi Ready chính là usable contract của capability; thường còn access/integration verification.

**Câu 3.** Vì sao cần start event rõ?  
**Đáp án:** Để các journey có cùng điểm bắt đầu và denominator có ý nghĩa.

**Câu 4.** Vì sao cần end event theo capability?  
**Đáp án:** Vì usable của database, repository và deployment có điều kiện khác nhau.

**Câu 5.** TTU có giống API latency?  
**Đáp án:** Không. TTU là wall-clock end-to-end tới kết quả sử dụng được.

**Câu 6.** Có nên bỏ pending requests khỏi dashboard?  
**Đáp án:** Không. Cần theo dõi pending count/age và censoring.

**Câu 7.** Có nên tính denied request là successful completion?  
**Đáp án:** Không. Đo time-to-decision và denial reason riêng.

**Câu 8.** Vì sao p90 hữu ích?  
**Đáp án:** Nó phản ánh tail và nhóm request chậm hơn median.

**Câu 9.** Có thể average p90 của từng team để ra p90 toàn platform?  
**Đáp án:** Không. Phải tính trên raw distribution phù hợp.

**Câu 10.** Retry có reset TTU không?  
**Đáp án:** Không nếu vẫn cùng journey; giữ original start và attempts.

**Câu 11.** Queue wait khác processing time thế nào?  
**Đáp án:** Queue wait là chờ được xử lý; processing là thời gian worker/provider thực thi.

**Câu 12.** Có thể cộng duration của hai stage chạy song song?  
**Đáp án:** Không để suy ra wall-clock TTU; cần critical path.

**Câu 13.** Event ingestion time có thay occurredAt?  
**Đáp án:** Không. Phải phân biệt thời điểm xảy ra và thời điểm analytics nhận.

**Câu 14.** Browser toast có đủ xác nhận usable?  
**Đáp án:** Không. Cần authoritative backend/verification event.

**Câu 15.** Vì sao cần stage ownership?  
**Đáp án:** Để tìm team/system có thể xử lý bottleneck.

**Câu 16.** Approval wait dài có phải luôn là platform failure?  
**Đáp án:** Không; cần phân biệt control time hợp lệ và routing/friction không cần thiết.

**Câu 17.** Có nên bỏ security scan để đạt TTU target?  
**Đáp án:** Không. Cải thiện orchestration và evidence flow, giữ guardrails.

**Câu 18.** Technical usable và user notified có giống nhau?  
**Đáp án:** Không. Có thể đo riêng để phát hiện handoff delay.

**Câu 19.** p50 giảm nhưng p90 tăng nói lên điều gì?  
**Đáp án:** Phần lớn request có thể nhanh hơn nhưng tail đang xấu đi; cần segmentation/stage analysis.

**Câu 20.** Metric TTU có cần version?  
**Đáp án:** Có. Thay start/end contract ảnh hưởng tính so sánh.

## 31. Checklist theo dõi thời gian tới khả năng sử dụng

- [ ] TTU được định nghĩa theo capability và user outcome.
- [ ] Start event là mốc canonical, có request/journey ID.
- [ ] End event xác nhận usable qua source có thẩm quyền.
- [ ] Request accepted, provisioned, Ready, accessible và usable được phân biệt.
- [ ] Technical TTU và perceived/handoff TTU được phân biệt khi cần.
- [ ] Contract version, owner và verification method được lưu.
- [ ] Queue, processing, approval, dependency, user wait và verification được tách.
- [ ] Parallel stages được phân tích theo critical path.
- [ ] Retry/rework không reset original journey clock.
- [ ] Pending/blocked/failed/cancelled/abandoned/unknown được tách riêng.
- [ ] Right-censored requests và pending age xuất hiện trên dashboard.
- [ ] p50/p90/p95 đi kèm sample size và observation window.
- [ ] Percentile tổng không được tạo bằng average percentile nhóm.
- [ ] Cohort/segmentation kiểm soát service class, environment, risk và workload mix.
- [ ] SLO có eligible population, target, window và exclusion rõ.
- [ ] Guardrails bảo vệ policy, security, access correctness và health.
- [ ] Domain events đến từ backend/provider/IAM/verifier có thẩm quyền.
- [ ] occurredAt, ingestedAt và source clock được phân biệt.
- [ ] Correlation IDs nối request, approval, provision, binding và verification.
- [ ] Deduplication, late-event reconciliation và clock-skew checks được triển khai.
- [ ] Manual intervention và user input wait được đo riêng.
- [ ] Dashboard có outcome, stage breakdown, tail, pending age và freshness.
- [ ] Privacy, purpose, aggregation, access và retention được định nghĩa.
- [ ] Metric changes có version/effective date và không sửa lịch sử âm thầm.
- [ ] Improvement hypothesis có primary metric và guardrails.
- [ ] TTU được dùng để cải thiện trải nghiệm, không tạo động cơ bỏ kiểm soát.
- [ ] STEP 4/readback không đồng nghĩa TTU telemetry/SLO đã triển khai hoặc QA học thuật.

## 32. Tổng kết

**Theo dõi thời gian từ yêu cầu đến khả năng sử dụng thực tế** là đo khoảng thời gian developer phải chờ để nhận được một capability có thể dùng được. Request accepted, resource provisioned hay provider Ready là các mốc trung gian; end event phải phản ánh usable contract cụ thể, ví dụ connection test từ consumer context, access binding hợp lệ hoặc deployment đã quan sát đúng revision và healthy.

Một metric đáng tin cần start/end semantics, eligible population, journey identity, stage timestamps, authoritative event sources và cách xử lý pending/failed/unknown. Phân tích cả wall-clock, queue, approval, provider execution, access binding, verification, retry và manual intervention. Dùng p50/p90/p95 và pending age để nhìn tail; không chỉ xem average hoặc completed-only duration.

TTU giúp tìm bottleneck và đặt SLO, nhưng không phải lý do bỏ security, approval, access verification hay data controls. Mục tiêu là giảm queue không cần thiết, sửa routing, parallelize dependency hợp lệ, cải thiện feedback và tự động hóa các bước an toàn. Khi time-to-usable giảm cùng lúc với verification quality, policy correctness và developer satisfaction được giữ vững, platform đang tạo ra cải thiện thực chất.

Khi service catalog và self-service API tạo request có identity/ownership rõ, provisioning workflow phát domain events, IAM/network/verification có stage contract, analytics nối được toàn journey và dashboard biến tail latency thành hành động có owner, **Internal Developer Platform trở thành sản phẩm nội bộ có thể chứng minh rằng developer nhận được năng lực cần thiết đúng lúc và sử dụng được trong công việc thực tế**.
