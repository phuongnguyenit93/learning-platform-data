# Theo dõi thời gian từ yêu cầu đến khả năng sử dụng thực tế

Một developer có thể gửi yêu cầu tạo service trong vài giây, nhưng phải chờ lâu hơn nhiều để có repository, database, runtime, pipeline, secret, deployment và endpoint hoạt động. Nếu IDP chỉ đo thời gian API trả về hoặc thời gian controller tạo xong resource đầu tiên, số liệu sẽ không phản ánh lúc developer thật sự có thể bắt đầu công việc.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Để đánh giá giá trị của nền tảng, cần theo dõi toàn bộ thời gian từ khi developer gửi yêu cầu đến khi tài nguyên và môi trường có thể sử dụng theo mục tiêu đã cam kết. Bài viết trình bày cách định nghĩa mốc bắt đầu/kết thúc, thu thập event, phân rã thời gian chờ và thời gian xử lý, đo percentile và SLO, tìm bottleneck, bảo đảm chất lượng dữ liệu và dùng kết quả để cải thiện golden path.

## 1. Đo thời gian đến khả năng sử dụng có ý nghĩa gì?

Time to usable là khoảng thời gian từ khi một yêu cầu hợp lệ được gửi vào IDP đến khi developer có thể sử dụng kết quả theo tiêu chí đã xác định. Với service mới, kết quả có thể là một ứng dụng đã được triển khai, endpoint truy cập được, workload identity hoạt động, dependency cần thiết sẵn sàng và thông tin vận hành đã được đăng ký.

Chỉ số này phản ánh trải nghiệm đầu-cuối mà developer cảm nhận. Nó bao gồm nhiều thành phần: kiểm tra policy, approval, provisioning, cấu hình, build, deploy, readiness và các bước xác minh sau cùng.

### 1.1. Phân biệt các mốc thời gian

| Mốc | Ý nghĩa | Có phải kết quả cuối? |
|---|---|---|
| Request submitted | Developer khởi tạo yêu cầu | Không |
| Request accepted | IDP xác thực request cơ bản và tạo operation | Không |
| Provisioning completed | Các resource được yêu cầu đã được cấp | Chưa chắc |
| Deployment completed | Deployment controller báo rollout hoàn tất | Chưa chắc |
| Ready | Các điều kiện readiness đã đạt | Gần với kết quả kỹ thuật cuối |
| First successful use | Developer hoặc smoke test thực hiện thành công thao tác đại diện | Bằng chứng sử dụng thực tế mạnh hơn |

Một API trả `202 Accepted` chỉ xác nhận request đã được tiếp nhận. Một database ở trạng thái `available` chỉ chứng minh provider đã cấp database. Cả hai đều chưa chứng minh service có thể kết nối và thực hiện công việc cần thiết.

### 1.2. Không đồng nhất ready với first use

Ready thường là trạng thái do hệ thống xác định dựa trên health check, dependency và policy. First successful use là lần đầu một actor thực hiện được thao tác đại diện. First use có thể đến muộn vì developer chưa quay lại, nên không phải lúc nào cũng phù hợp làm SLI vận hành.

Nên đo riêng:

- **Time to technical readiness:** từ request đến khi hệ thống xác minh resource/service đạt readiness contract.
- **Time to first successful use:** từ request đến thao tác đầu tiên thành công của developer hoặc synthetic test đại diện.
- **Time to first productive change:** từ request đến khi developer hoàn thành thay đổi có giá trị đầu tiên, nếu tổ chức có thể đo bằng dữ liệu phù hợp và có kiểm soát quyền riêng tư.

Các chỉ số này trả lời câu hỏi khác nhau. Không thay thế lẫn nhau trong dashboard.

## 2. Xác định chính xác điểm bắt đầu và điểm kết thúc

Một metric chỉ có thể so sánh khi mọi nhóm dùng cùng định nghĩa. Nếu team này bắt đầu từ lúc click nút, team khác bắt đầu khi API trả `202`, còn team thứ ba bắt đầu khi worker nhận message, kết quả sẽ không cùng ý nghĩa.

### 2.1. Mốc bắt đầu

Với metric vận hành chính, có thể dùng thời điểm server tiếp nhận request hợp lệ và tạo operation ID (`request_accepted_at`). Mốc này có thể ghi nhận ổn định ở phía server, không phụ thuộc đồng hồ máy người dùng.

Nếu muốn đo toàn bộ thời gian developer chờ từ lúc bắt đầu tương tác, bổ sung `request_initiated_at` do client gửi kèm telemetry. Cần tách thời gian validation/form từ thời gian xử lý phía platform và cân nhắc sai lệch đồng hồ client.

### 2.2. Mốc kết thúc

Mốc kết thúc nên là thời điểm hệ thống xác minh tất cả điều kiện readiness bắt buộc đã đạt. Ví dụ với golden path tạo service:

- Repository và branch protection đã sẵn sàng.
- Runtime resource đã được cấp và cấu hình đúng.
- Database/network/secret reference cần thiết đã sẵn sàng.
- Artifact đúng version đã được deploy.
- Application readiness và smoke test đại diện thành công.
- Catalog hiển thị trạng thái, owner, endpoint và liên kết vận hành chính xác.

Không đánh dấu ready chỉ vì tất cả job đã được enqueue hoặc provider API trả thành công.

### 2.3. Readiness contract theo loại capability

Không phải mọi request đều cần cùng một điều kiện kết thúc. Tạo repository có thể kết thúc khi repository, protection rules và catalog mapping đã có. Tạo một service production-ready cần nhiều điều kiện hơn. IDP nên định nghĩa readiness contract theo capability/profile và version hóa nó.

### 2.4. Terminal states

Operation có thể kết thúc ở `ready`, `failed`, `cancelled`, `expired` hoặc `manual_intervention`. Chỉ tính duration cho operation thành công không đủ để đánh giá trải nghiệm. Cần báo cáo riêng tỷ lệ thành công, thất bại, hủy, timeout và chưa hoàn tất.

## 3. Mô hình các giai đoạn của journey

Để biết vì sao một request mất nhiều thời gian, cần chia journey thành những phase có ý nghĩa. Phase nên phản ánh trạng thái và dependency, không nhất thiết tương ứng một service riêng.

### 3.1. Các phase tham khảo

| Phase | Bắt đầu/kết thúc | Ví dụ hoạt động |
|---|---|---|
| Request validation | Nhận request đến khi policy/quota preflight hoàn tất | Schema, identity, entitlement, quota |
| Approval | Gửi approval đến khi có quyết định | Owner/security/cost approval |
| Queue wait | Event được publish đến khi worker bắt đầu | Broker backlog, worker capacity |
| Provisioning | Worker bắt đầu đến khi provider resource sẵn sàng | Repository, database, network, cluster resource |
| Configuration | Resource sẵn sàng đến khi policy/configuration được áp dụng | Secret reference, IAM, DNS, network rules |
| Build | Build bắt đầu đến khi artifact sẵn sàng | Compile, test, image build, signing |
| Deployment | Deploy bắt đầu đến khi rollout hoàn tất | Apply manifest, rollout, traffic routing |
| Verification | Rollout hoàn tất đến khi readiness contract đạt | Health check, smoke test, connection test |
| Catalog/notification | Cập nhật metadata và gửi kết quả | Catalog projection, dashboard, notification |

### 3.2. Tổng thời gian và thời gian từng phase

Nếu các phase chạy tuần tự, tổng thời gian gần bằng tổng duration từng phase. Nếu có bước chạy song song, tổng thời gian là critical path dài nhất cộng thời gian chờ giữa các nhánh. Không cộng mọi phase song song rồi gọi đó là elapsed time.

### 3.3. Critical path

Ví dụ, repository provisioning và database provisioning có thể chạy song song. Deployment chỉ bắt đầu khi cả hai hoàn tất. Khi đó critical path là nhánh chậm hơn cộng deployment/verification, không phải tổng thời gian của hai nhánh.

```mermaid
flowchart TD
    A[Request accepted] --> B[Policy and quota check]
    B --> C[Create operation]
    C --> D[Repository provisioning]
    C --> E[Database provisioning]
    D --> F[Configure pipeline and branch rules]
    E --> G[Configure network and secret access]
    F --> H[Deploy application]
    G --> H
    H --> I[Readiness and smoke verification]
    I --> J[Service ready]
```

### 3.4. Không để phase overlap làm sai tổng

Nếu approval và capacity reservation chạy song song, cần lưu start/end cho từng phase và quan hệ dependency. Dashboard có thể hiển thị duration từng phase để tìm bottleneck, nhưng tổng user wait phải được tính từ mốc đầu đến mốc cuối theo wall-clock.

## 4. Thiết kế event schema để đo journey

Telemetry cần đủ thông tin để liên kết request, operation, resource và phase mà không lưu secret hoặc dữ liệu không cần thiết.

### 4.1. Event fields gợi ý

- `event_id`: định danh duy nhất của event.
- `event_type`: request accepted, phase started/completed, state changed, ready, failed.
- `occurred_at`: thời điểm event xảy ra theo UTC.
- `ingested_at`: thời điểm hệ thống telemetry nhận event.
- `operation_id`: định danh xuyên suốt journey.
- `request_id` và `correlation_id`/`trace_id`.
- `service_id`, `owner_team`, `environment`.
- `template_id` và `template_version`.
- `resource_profile` và `profile_version`.
- `phase` và `phase_attempt`.
- `status` và `reason_code`.
- `provider` hoặc dependency category.
- `readiness_contract_version`.

### 4.2. Ví dụ event

```json
{
  "eventId": "evt-1042-ready",
  "eventType": "service.ready",
  "occurredAt": "2026-12-01T08:14:32.500Z",
  "ingestedAt": "2026-12-01T08:14:32.740Z",
  "operationId": "op-orders-1042",
  "correlationId": "corr-e2e-1042",
  "serviceId": "orders-api",
  "ownerTeam": "team-order-platform",
  "environment": "staging",
  "template": {
    "id": "service-go-standard",
    "version": "3.4.1"
  },
  "phase": "verification",
  "status": "succeeded",
  "readinessContractVersion": "2"
}
```

Ví dụ chỉ chứa metadata vận hành. Không ghi password, token, private key, payload nghiệp vụ hoặc thông tin cá nhân không cần thiết vào event.

### 4.3. Event time và processing time

`occurred_at` mô tả thời điểm event xảy ra; `ingested_at` cho biết khi telemetry nhận được event. Chênh lệch lớn có thể phản ánh backlog, buffering hoặc mất kết nối. Nếu chỉ dùng ingestion time, dashboard có thể gán sai thời điểm hoàn thành khi event đến muộn.

### 4.4. Event phải idempotent và có thể deduplicate

Một event có thể được publish lại. Dùng `event_id` ổn định hoặc key kết hợp operation/phase/attempt để loại bản sao. Không cộng duration nhiều lần vì cùng event được giao lại.

### 4.5. State transition và event ordering

Event có thể đến sai thứ tự do queue, retry hoặc clock skew. Consumer nên kiểm tra sequence/version hoặc transition validity. Không suy ra journey hoàn tất chỉ vì event `service.ready` đến trước event `phase.started` do ingestion delay.

## 5. Đo wall-clock, active time và waiting time

Developer quan tâm tổng thời gian chờ. Platform team cần thêm phân rã để xác định phần nào có thể cải thiện.

### 5.1. Gross elapsed time

Gross elapsed time là khoảng thời gian thực từ `request_accepted_at` đến `usable_at`. Nó bao gồm queue wait, approval, provider delay, retry, maintenance và thời gian người dùng phản hồi nếu workflow chờ họ.

Đây là chỉ số chính phản ánh trải nghiệm đầu-cuối. Không nên loại bỏ approval wait hoặc provider wait khỏi số liệu chính chỉ để làm metric đẹp hơn.

### 5.2. Active processing time

Active processing time là tổng thời gian hệ thống thực sự thực hiện công việc: validate, gọi provider, cấu hình, build, deploy và verify. Nó giúp đo hiệu quả xử lý của platform, nhưng không thay thế gross elapsed time.

### 5.3. Queue/wait time

Wait time gồm thời gian chờ worker, approval, quota/capacity slot, provider rate limit hoặc thao tác của developer. Nên phân loại rõ từng loại chờ và owner/dependency liên quan.

### 5.4. Ví dụ phân rã

| Thành phần | Duration |
|---|---:|
| Validation và policy | 20 giây |
| Approval wait | 4 phút |
| Queue wait | 1 phút 30 giây |
| Provider provisioning | 3 phút |
| Configuration | 1 phút |
| Build và deploy | 2 phút 30 giây |
| Verification | 1 phút |
| **Gross elapsed** | **13 phút 20 giây** |

Nếu chỉ cộng active processing time, con số có thể nhỏ hơn đáng kể. Dashboard cần hiển thị cả gross elapsed và breakdown, để tránh hiểu sai rằng developer chỉ chờ 9 phút khi họ thực tế chờ hơn 13 phút.

### 5.5. Người dùng không phản hồi

Nếu approval hoặc input bổ sung đang chờ developer, vẫn nên tính vào gross elapsed vì journey chưa hoàn tất. Có thể hiển thị riêng `user_action_wait` để phân biệt nguyên nhân, nhưng không âm thầm loại khỏi user-facing metric.

## 6. Định nghĩa SLI và SLO cho time to usable

SLI là cách đo một thuộc tính dịch vụ; SLO là mục tiêu nội bộ cho SLI trong một khoảng thời gian. Với time to usable, cần định nghĩa population, start/end event, success condition và percentile/threshold.

### 6.1. Ví dụ SLI

`time_to_usable_seconds` có thể được tính cho các operation hợp lệ đạt `ready` trong một cửa sổ đo. Bên cạnh đó, đo `journey_success_ratio` để biết bao nhiêu request hợp lệ thực sự hoàn tất.

### 6.2. Ví dụ SLO

Một mục tiêu minh họa:

- 90% request tạo service từ golden path tiêu chuẩn đạt readiness trong 15 phút.
- 95% request tạo database dev đạt readiness trong 8 phút.
- Tỷ lệ request hợp lệ đạt terminal state thành công trong thời gian quy định đạt 99%.

Các ngưỡng này chỉ minh họa. SLO thực tế phải dựa trên baseline, criticality, provider capability và kỳ vọng developer.

### 6.3. Percentile thay vì chỉ average

Average có thể bị che bởi một số request rất nhanh trong khi một nhóm lớn vẫn chậm. Theo dõi p50, p75, p90 và p95 giúp hiểu phân phối. Với journey quan trọng, p99 có thể hữu ích nếu có đủ volume và dữ liệu ổn định.

### 6.4. Thành công và thất bại phải được báo cáo cùng nhau

Nếu chỉ tính duration của operation thành công, hệ thống có thể trông nhanh hơn bằng cách để request khó thất bại hoặc pending vô thời hạn. Báo cáo cần đi kèm:

- Success rate.
- Failure rate và reason.
- Cancellation/abandonment rate.
- Timeout rate.
- Pending operation age.
- Số operation chưa đạt terminal state.

Không bỏ các operation thất bại khỏi báo cáo tổng mà không nêu rõ cách xử lý.

### 6.5. Incomplete/censored journeys

Một request chưa hoàn tất tại thời điểm truy vấn chưa có duration cuối. Có thể theo dõi age hiện tại và tỷ lệ vượt deadline. Không gán duration bằng 0 hoặc loại bỏ toàn bộ các request đang pending; điều đó tạo bias về các journey nhanh.

## 7. Phân đoạn metric để tìm nơi chậm

Một con số toàn module không đủ để hành động. Cần phân đoạn theo những yếu tố làm thay đổi journey và có thể gắn với owner.

### 7.1. Các chiều phân đoạn hữu ích

- Template ID/version.
- Resource profile/version.
- Environment: development, staging, production.
- Resource type/provider/region.
- Owner team hoặc business unit theo quyền xem.
- Journey type: create service, create database, deploy, environment setup.
- Approval path và policy version.
- Success/failure state.
- Time window và release/platform version.

### 7.2. Tránh cardinality quá cao

Không đưa user ID, request ID hoặc resource ID làm metric label trong hệ thống time-series nếu volume lớn. Những ID này phù hợp với logs/traces/event store. Metrics nên dùng dimensions có cardinality được kiểm soát như template, environment, provider và phase.

### 7.3. So sánh cohort công bằng

So sánh hai template cần cùng loại resource, environment, profile và readiness contract hoặc phải nêu khác biệt. Một template staging không nên được so trực tiếp với journey production có approval và multi-zone provisioning mà không phân tích điều kiện.

### 7.4. Theo dõi theo team mà vẫn bảo vệ quyền riêng tư

Team-level breakdown có thể giúp platform team tìm nhóm gặp khó khăn, nhưng dashboard cần authorization. Không công khai ranking để gây áp lực hoặc diễn giải metric như đánh giá năng suất cá nhân.

## 8. Phân tích bottleneck và critical path

Khi p90 tăng, cần biết phase nào đóng góp nhiều nhất và liệu đó là thay đổi của platform, provider hay quy trình approval.

### 8.1. Phân rã theo phase

Theo dõi p50/p90 duration cho từng phase: validation, approval, queue, provisioning, configuration, build, deploy và verification. So sánh theo thời gian để phát hiện phase nào thay đổi sau một release hoặc provider update.

### 8.2. Queue wait và worker saturation

Nếu queue wait tăng cùng queue depth và worker saturation, vấn đề có thể là capacity của worker pool hoặc concurrency limit. Nếu queue depth thấp nhưng provider phase chậm, cần xem API latency, rate limit và provider quota.

### 8.3. Approval wait

Approval có thể chiếm phần lớn gross elapsed. Đo thời gian chờ theo loại approval, owner role và thời điểm trong tuần. Nếu approval thường bị chậm vì thiếu thông tin, cải thiện request context; nếu approval không cần thiết cho profile rủi ro thấp, xem lại policy.

### 8.4. Provisioning và external dependencies

Provider API latency, regional capacity, DNS, image pull, certificate issuance hoặc secrets manager có thể tạo bottleneck. Gắn trace spans với provider request ID để xác định dependency chậm.

### 8.5. Parallelism và critical path

Nếu hai nhánh provision có thể chạy song song, kiểm tra xem workflow có thực sự thực thi song song hay vô tình tuần tự hóa. Nhưng không tăng parallelism nếu provider quota hoặc consistency constraint không cho phép.

### 8.6. Phân biệt chậm thật và telemetry chậm

Nếu event `ready` xảy ra sớm nhưng ingestion trễ, metric tính bằng `ingested_at` sẽ báo sai. So sánh `occurred_at`, `ingested_at`, trace duration và operation state để xác định bottleneck là workflow hay telemetry pipeline.

## 9. Đồng bộ thời gian và chất lượng dữ liệu

Duration phụ thuộc timestamp. Nếu các service dùng clock lệch nhau, phase có thể có duration âm hoặc tổng thời gian không khớp.

### 9.1. UTC và clock synchronization

Event timestamp nên dùng UTC và format nhất quán. Đồng bộ clock trên host/container bằng cơ chế chuẩn của nền tảng. Với duration trong cùng process, ưu tiên monotonic clock để tránh wall clock bị điều chỉnh.

### 9.2. Server-side timestamps

Các mốc chính như request accepted, phase started/completed và ready nên được ghi ở server sở hữu transition. Client timestamp có thể dùng để đo perceived latency bổ sung, nhưng không nên là nguồn duy nhất cho SLO vận hành.

### 9.3. Missing và duplicate events

Thiếu `phase.completed` có thể khiến duration không tính được. Duplicate event có thể làm tăng số operation hoặc cộng phase nhiều lần. Cần event schema validation, deduplication và reconciliation với operation state.

### 9.4. Out-of-order events

Queue hoặc telemetry pipeline có thể giao event không đúng thứ tự. Dùng sequence number, state version hoặc occurred time với tolerance; không giả định ingestion order là lifecycle order.

### 9.5. Data quality metrics

Theo dõi:

- Tỷ lệ operation có đủ start/end events.
- Tỷ lệ event duplicate và out-of-order.
- Tỷ lệ timestamp lệch hoặc duration âm.
- Chênh lệch event time và ingestion time.
- Tỷ lệ operation không liên kết được với service/template.
- Tỷ lệ readiness event thiếu contract version.

Metric time-to-usable không đáng tin nếu telemetry coverage thấp hoặc event semantics thay đổi mà không version hóa.

## 10. Thiết kế dashboard cho developer và platform owner

Hai nhóm cần góc nhìn khác nhau. Developer muốn biết request của mình đang ở đâu và khi nào có thể sử dụng. Platform owner muốn biết xu hướng, bottleneck và nơi cần đầu tư.

### 10.1. Operation detail cho developer

Trang operation nên hiển thị:

- Thời điểm request được nhận.
- Trạng thái hiện tại và phase đang chạy.
- Các bước đã hoàn tất và bước đang chờ.
- Elapsed time hiện tại.
- Lý do đang chờ approval/provider/capacity nếu được phép công khai.
- Estimate hoặc target time nếu có cơ sở.
- Action cần developer thực hiện.
- Correlation ID và support link.

Không hiển thị thông tin nhạy cảm của dependency hoặc tenant khác.

### 10.2. Dashboard cho platform owner

Dashboard tổng quan có thể gồm:

- p50/p90/p95 time-to-usable theo journey.
- Success/failure/timeout/pending rate.
- Duration từng phase và critical path.
- Top bottleneck theo provider/template/environment.
- Queue age, worker capacity và provider latency.
- Approval wait distribution.
- Readiness failure và false-ready incidents.
- Data quality/telemetry coverage.
- So sánh trước/sau release hoặc thay đổi golden path.

### 10.3. Baseline và trend

Đo baseline trong một khoảng đủ đại diện trước khi thay đổi. So sánh theo cùng cohort và lưu release/template version. Không kết luận cải thiện chỉ từ một ngày có traffic thấp hoặc một nhóm request đơn giản.

### 10.4. Alert theo SLO và bottleneck

Alert có thể kích hoạt khi p90 vượt SLO, success rate giảm hoặc pending age vượt deadline. Alert nên kèm phase, provider, template, owner và runbook để người trực có thể hành động.

## 11. Kết nối time-to-usable với developer experience

Thời gian ngắn là một phần của trải nghiệm, nhưng chưa đủ để nói IDP tạo giá trị. Journey nhanh nhưng hay lỗi, thiếu tài liệu hoặc tạo resource không đúng nhu cầu vẫn gây thêm công việc cho developer.

### 11.1. Metrics bổ sung

- Journey completion/success rate.
- Số lần developer phải retry hoặc nhập lại thông tin.
- Tỷ lệ request cần hỗ trợ thủ công.
- Số lần phải chuyển qua ticket hoặc chat ngoài IDP.
- Tỷ lệ resource được sử dụng sau khi tạo.
- Thời gian đến first successful use.
- Developer satisfaction/feedback sau journey.
- Tỷ lệ deprovision/cleanup đúng hạn.

### 11.2. Không tối ưu tốc độ bằng cách bỏ readiness

Nếu giảm thời gian bằng cách đánh dấu ready trước khi database, secret hoặc network thực sự hoạt động, metric có thể đẹp nhưng developer gặp lỗi ngay khi sử dụng. Theo dõi false-ready và post-ready incident như guardrail.

### 11.3. Không biến metric thành KPI cá nhân

Time-to-usable phản ánh cả hệ thống, provider, policy, approval và workflow. Không dùng metric này để xếp hạng developer hoặc kết luận team làm việc kém. Dùng nó để tìm friction trong sản phẩm nền tảng và cải thiện quy trình.

## 12. Đo tác động của thay đổi golden path

Khi thay template, worker capacity hoặc provider integration, cần đánh giá thay đổi có thực sự cải thiện journey hay chỉ chuyển thời gian sang phase khác.

### 12.1. Thiết lập baseline

Ghi nhận phân phối trước thay đổi theo journey, environment, profile và template version. Đảm bảo sample size đủ và không trộn các nhóm có approval/readiness khác nhau.

### 12.2. Thay đổi từng yếu tố có thể đo

Ví dụ tăng worker concurrency, cache metadata hoặc parallelize repository/database provisioning. Ghi release marker và so sánh phase duration trước/sau. Nếu thay nhiều thứ cùng lúc, khó xác định yếu tố tạo tác động.

### 12.3. Canary hoặc rollout theo cohort

Có thể đưa golden path mới cho một nhóm service trước, giữ cohort đối chứng tương đồng nếu phù hợp. Theo dõi time-to-usable cùng success rate, resource quality, security failures và cost.

### 12.4. Đọc kết quả cùng guardrails

Một thay đổi làm p90 giảm nhưng provisioning failure tăng hoặc resource quality giảm không phải cải thiện toàn diện. Cần xét:

- Time-to-usable p50/p90/p95.
- Journey success rate.
- Post-ready incident/rollback rate.
- Policy/security failure.
- Cost/resource overprovisioning.
- Support ticket và manual intervention.

### 12.5. Định nghĩa trước tiêu chí thành công

Trước rollout, nêu metric chính, guardrails, cohort, thời gian quan sát và điều kiện rollback. Điều này giảm nguy cơ chọn metric có lợi sau khi đã xem kết quả.

## 13. API và event contract cho journey measurement

Measurement nên được xây dựng trong API/workflow contract thay vì ghép log tự do sau này.

### 13.1. Operation resource

API có thể trả operation resource với `createdAt`, `acceptedAt`, `currentPhase`, `phaseStartedAt`, `state`, `readyAt` và `correlationId`. Trạng thái hiện tại là snapshot; event stream là lịch sử transition.

### 13.2. Event envelope

```json
{
  "schemaVersion": "1.0",
  "eventId": "evt-1042-provisioning-started",
  "eventType": "operation.phase.started",
  "occurredAt": "2026-12-01T08:04:10Z",
  "operationId": "op-orders-1042",
  "sequence": 12,
  "serviceId": "orders-api",
  "phase": "provisioning",
  "attempt": 1,
  "attributes": {
    "provider": "cloud-database",
    "resourceType": "postgresql"
  }
}
```

Event contract cần version hóa. Consumer cũ phải xử lý field additive theo compatibility rule hoặc từ chối rõ khi schema không tương thích.

### 13.3. Không dùng event measurement để điều khiển state tùy tiện

Telemetry pipeline có thể trễ hoặc mất event. Operation state store có thẩm quyền cho lifecycle; measurement event dùng để phân tích và dashboard. Cần reconciliation job để phát hiện thiếu event từ operation state, không dùng analytics store thay thế authoritative state.

### 13.4. Truy vết end-to-end

Giữ correlation ID từ API qua queue, worker, provider adapter, deployment và readiness check. Provider request ID có thể lưu như metadata để điều tra. Trace context cần được truyền qua async boundary theo chuẩn đã chọn.

## 14. Bảo vệ dữ liệu và quyền truy cập telemetry

Measurement không nên trở thành một hệ thống theo dõi cá nhân hoặc nơi lưu payload nhạy cảm.

### 14.1. Data minimization

Chỉ thu thập field cần cho journey measurement. Thường không cần email cá nhân, nội dung source code, secret value, request body đầy đủ hoặc dữ liệu khách hàng để đo thời gian provisioning.

### 14.2. Pseudonymous identifiers

Nếu cần phân tích hành vi theo actor, dùng identifier phù hợp và có kiểm soát quyền truy cập/retention. Dashboard tổng hợp nên ưu tiên team, template và journey cohort thay vì cá nhân.

### 14.3. Retention và access control

Raw events, traces và aggregated metrics có thể cần retention khác nhau. Áp dụng RBAC/ABAC, audit truy cập và chính sách xóa dữ liệu. Không để mọi developer xem operation metadata của team khác.

### 14.4. Không log secret hoặc nội dung nhạy cảm

Event chỉ nên lưu resource type, provider category, phase và status. Redact token, password, private key, connection string và payload nghiệp vụ. Correlation ID phải đủ để tìm trace nhưng không chứa dữ liệu bí mật.

## 15. Ví dụ end-to-end: đo thời gian tạo orders-api

Giả sử developer gửi yêu cầu tạo `orders-api` từ golden path tiêu chuẩn trong staging. IDP tạo repository, database, runtime, pipeline, secret reference, deployment và readiness record.

### 15.1. Các timestamp chính

| Event | Timestamp minh họa |
|---|---|
| `request.accepted` | 08:00:00 |
| `policy.completed` | 08:00:20 |
| `approval.completed` | 08:04:20 |
| `queue.worker.started` | 08:05:50 |
| `repository.ready` | 08:07:10 |
| `database.ready` | 08:08:50 |
| `configuration.completed` | 08:09:40 |
| `deployment.completed` | 08:12:10 |
| `readiness.verified` | 08:13:20 |
| `service.ready` | 08:13:25 |

Gross time-to-usable từ `request.accepted` đến `service.ready` là 13 phút 25 giây. Nếu đo từ lúc developer bắt đầu nhập form, cần thêm `request.initiated` và báo riêng khoảng thời gian đó.

### 15.2. Phân rã bottleneck

Approval chờ 4 phút; queue chờ 1 phút 30 giây; provisioning database chậm hơn repository. Nếu p90 của nhiều request có cùng pattern, platform team có thể cải thiện approval routing, worker capacity hoặc provider integration.

### 15.3. Xác minh usability

Sau `service.ready`, synthetic smoke test dùng đúng workload identity kết nối database và gọi endpoint đại diện. Nếu smoke test thất bại, không ghi `first_successful_use`; operation có thể chuyển `degraded` hoặc `verification_failed` theo contract.

### 15.4. Nếu operation thất bại

Giả sử database được tạo nhưng secret policy không cấp được. Journey phải được ghi là failed/partial với phase và reason. Không tính nó như một request thành công nhanh vì chỉ có resource đầu tiên đã tồn tại. Theo dõi thời gian đến failure, manual recovery và cleanup riêng.

### 15.5. Dashboard sau nhiều request

Sau đủ volume, dashboard có thể hiển thị p50/p90/p95 theo template/profile, success rate, phase duration, queue age và approval wait. Kết quả nên so sánh cùng cohort và readiness contract version.

## 16. Những sai lầm thường gặp

- **Dùng thời điểm API trả `202` làm kết thúc:** request mới chỉ được nhận. Đo đến readiness/usable condition.
- **Không thống nhất mốc bắt đầu:** metric giữa team không thể so sánh. Chuẩn hóa event và timestamp semantics.
- **Đo ready khi resource mới tồn tại:** endpoint hoặc credential có thể chưa hoạt động. Dùng readiness contract và smoke test.
- **Chỉ báo average:** tail latency bị che. Theo dõi percentile và phân phối.
- **Chỉ tính operation thành công:** thất bại/pending biến mất khỏi báo cáo. Báo success, failure, timeout và incomplete riêng.
- **Loại approval wait khỏi gross time:** làm metric đẹp nhưng không phản ánh developer wait. Hiển thị gross và phase breakdown.
- **Cộng duration các phase song song:** kết quả lớn hơn wall-clock. Dùng critical path và interval semantics.
- **Dùng ingestion time thay event time:** telemetry lag bị hiểu nhầm thành platform chậm. Lưu cả hai timestamp.
- **Không deduplicate event:** retry làm tăng số journey hoặc phase duration. Dùng event ID/sequence.
- **Đưa request ID vào metric labels:** cardinality tăng mạnh. Dùng IDs trong logs/traces, metrics dùng dimensions kiểm soát.
- **So sánh template khác điều kiện:** kết luận sai về hiệu quả. Phân cohort theo profile, environment và readiness contract.
- **Tối ưu tốc độ bằng cách hạ readiness:** false-ready và incident tăng. Dùng guardrail chất lượng và security.
- **Dùng metric để xếp hạng cá nhân:** tạo hành vi gaming và làm giảm niềm tin. Đo hệ thống và friction, không đánh giá cá nhân.
- **Không kiểm tra data quality:** event thiếu hoặc lệch làm dashboard không đáng tin. Theo dõi telemetry coverage và reconcile.

## 17. Checklist theo dõi thời gian đến khả năng sử dụng

Trước khi công bố time-to-usable metric hoặc SLO, hãy xác nhận:

- [ ] Có định nghĩa rõ request hợp lệ và mốc bắt đầu.
- [ ] Có readiness contract theo capability/profile và version.
- [ ] Phân biệt accepted, provisioned, deployed, ready và first successful use.
- [ ] Event schema có operation ID, event ID, correlation ID, phase và timestamp.
- [ ] Timestamp dùng UTC; duration cùng process dùng monotonic clock khi phù hợp.
- [ ] Có cả occurred time và ingestion time.
- [ ] Event duplicate/out-of-order/missing được xử lý và đo lường.
- [ ] Phase model phản ánh dependency và nhánh song song.
- [ ] Gross elapsed, active processing và wait time được báo cáo riêng.
- [ ] Approval/user wait không bị âm thầm loại khỏi user-facing metric.
- [ ] Success, failure, cancellation, timeout và pending được báo cáo cùng nhau.
- [ ] SLI/SLO có population, threshold, percentile và measurement window rõ.
- [ ] Có p50/p90/p95 và phân đoạn theo template, profile, environment, provider.
- [ ] Metrics tránh cardinality cao và không tiết lộ dữ liệu team khác.
- [ ] Dashboard operation hiển thị phase, elapsed time, reason và next action.
- [ ] Dashboard platform hiển thị bottleneck, critical path, SLO và data quality.
- [ ] Có baseline và cohort tương đồng trước/sau thay đổi.
- [ ] Guardrails bao gồm success rate, false-ready, security, cost và support burden.
- [ ] Telemetry chỉ thu thập dữ liệu cần thiết; không lưu secret/payload nhạy cảm.
- [ ] Có owner cho metric, event contract, dashboard và remediation.

Theo dõi thời gian từ yêu cầu đến khả năng sử dụng thực tế giúp IDP đo đúng trải nghiệm mà developer nhận được. Mốc kết thúc phải phản ánh readiness đã được xác minh; phân rã phase phải cho thấy thời gian xử lý, chờ và critical path; success rate và incomplete journeys phải được báo cáo cùng percentile. Khi event contract nhất quán, timestamp đáng tin, dashboard phân đoạn đúng cohort và kết quả được dùng để cải thiện golden path với các guardrail chất lượng, đội nền tảng có thể giảm thời gian chờ mà vẫn duy trì độ tin cậy và khả năng vận hành của dịch vụ.
