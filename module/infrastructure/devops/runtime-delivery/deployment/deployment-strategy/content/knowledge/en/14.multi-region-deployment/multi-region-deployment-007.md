# Tạm dừng toàn bộ chiến dịch khi một vùng phát hiện sự cố

> **Chương:** Triển khai đa vùng  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Một chiến dịch triển khai đa vùng thường nâng cấp cùng một release qua nhiều region theo thứ tự hoặc theo các wave song song. Nếu một region phát hiện lỗi sau khi nhận phiên bản mới, tiếp tục promotion ở các region khác có thể mở rộng phạm vi ảnh hưởng và làm việc điều tra khó hơn. Vì vậy, chiến dịch cần có cơ chế **pause toàn cục**: ngăn các bước triển khai mới trên tất cả region khi một sự cố đáp ứng điều kiện đã định.

Pause toàn cục là thao tác điều phối release. Nó dừng việc bắt đầu target mới, tăng traffic, promotion hoặc migration tiếp theo trong campaign. Nó không mặc định tắt ứng dụng, rút traffic của mọi region hay rollback toàn bộ fleet. Các workload đang phục vụ vẫn tiếp tục hoạt động theo trạng thái hiện tại, trừ khi runbook yêu cầu hành động riêng để bảo vệ người dùng.

Sau bài học, người học có thể:

- Phân biệt pause campaign với dừng service, freeze release và rollback.
- Thiết kế trigger theo sức khỏe region, SLO, metric nghiệp vụ và mức độ tin cậy của tín hiệu.
- Dừng promotion toàn cục dù các region khác vẫn đang khỏe.
- Xử lý an toàn thao tác đang chạy và lệnh triển khai đang chờ.
- Duy trì trạng thái nhất quán giữa control plane và các regional controller.
- Quyết định resume theo từng wave hoặc rollback phạm vi phù hợp.
- Diễn tập sự cố regional, lỗi control plane, mất telemetry và tình huống pause bị gửi lặp.

## 1. Vì sao một region có thể làm dừng cả campaign?

Trong chiến dịch đa vùng, các region thường nhận cùng artifact, cấu hình hoặc migration nhưng ở thời điểm khác nhau. Một lỗi chỉ xuất hiện tại một vùng vẫn có thể báo hiệu vấn đề chung:

- Image mới không tương thích với một loại instance, kernel, kiến trúc CPU hoặc cấu hình network.
- Thay đổi schema/event gây lỗi khi dữ liệu hoặc consumer ở một vùng khác với môi trường kiểm thử.
- Migration làm tăng lock, replication lag hoặc tải database vượt ngưỡng.
- Cấu hình IAM, secret, certificate hoặc DNS không đúng ở một region.
- Lỗi code chỉ xuất hiện với traffic, tenant, locale hoặc dependency đặc thù của region đó.
- Release làm tăng lỗi nghiệp vụ hoặc latency vượt SLO dù health check của Pod vẫn xanh.

Nếu campaign tiếp tục promotion, thêm region có thể gặp cùng lỗi hoặc làm tăng tải lên dependency đang suy yếu. Pause toàn cục tạo thời gian để xác định liệu sự cố là cục bộ hay là dấu hiệu của regression trong release.

### 1.1. Pause campaign khác với pause một region

| Hành động | Phạm vi | Tác động |
|---|---|---|
| Pause một target | Một cluster, cell hoặc tenant | Target đó không tiến thêm bước; target khác có thể tiếp tục nếu policy cho phép |
| Pause một region | Tất cả target trong region | Ngăn rollout mới trong region đó; region khác có thể tiếp tục theo policy |
| Pause toàn campaign | Tất cả target thuộc release campaign | Dừng bắt đầu hoặc promotion trên mọi region |
| Freeze release | Một khoảng thời gian hoặc nhóm release | Ngăn khởi động release mới theo lịch/policy |
| Stop service | Một workload hoặc service | Có thể gây downtime hoặc giảm capacity phục vụ |
| Rollback | Một target, region hoặc toàn campaign | Đưa workload/traffic về phiên bản an toàn nếu tương thích |

Pause toàn campaign là một biện pháp bảo toàn trạng thái rollout. Nó không thay thế incident response và không tự sửa lỗi của region đang gặp sự cố.

### 1.2. Khi nào nên pause toàn campaign?

Nên cân nhắc pause toàn cục khi có bằng chứng cho thấy lỗi có thể liên quan đến release hoặc có nguy cơ lan sang region khác:

- Regression cùng version xuất hiện ở một hoặc nhiều region.
- Metric nghiệp vụ quan trọng giảm vượt ngưỡng.
- Lỗi schema, migration, event contract hoặc dữ liệu có thể ảnh hưởng các region chưa nâng cấp.
- Dependency dùng chung bị quá tải hoặc có nguy cơ mất tính nhất quán.
- Artifact, cấu hình, secret hoặc provenance của release bị nghi ngờ.
- Mất telemetry ở mức khiến không thể đánh giá an toàn các wave tiếp theo.
- Incident commander hoặc release authority ra lệnh dừng theo runbook.

Nếu lỗi đã được chứng minh là cục bộ, có thể giữ region đó ở trạng thái paused và cho các region độc lập tiếp tục. Quyết định này cần dựa trên kiến trúc, dependency, dữ liệu và bằng chứng; không mặc định một region khỏe nghĩa là region khác an toàn.

## 2. Định nghĩa trạng thái campaign và regional rollout

Muốn pause đúng, hệ thống phải biết campaign đang ở trạng thái nào và mỗi region đã thực hiện đến bước nào. Một trường `paused: true` đơn lẻ không đủ để điều phối các thao tác phân tán.

### 2.1. State machine cấp campaign

Các trạng thái gợi ý:

| Trạng thái | Ý nghĩa | Hành vi của orchestrator |
|---|---|---|
| Draft | Campaign chưa được phê duyệt | Không gửi lệnh triển khai |
| Preflight | Đang kiểm tra artifact, cấu hình, capacity và compatibility | Chỉ chạy các kiểm tra được phép; chưa promotion |
| Running | Campaign đang thực hiện các wave | Có thể bắt đầu target theo policy |
| Pausing | Đã nhận yêu cầu pause, đang chặn lệnh mới và đồng bộ controller | Không nhận promotion mới; xử lý command đang chờ |
| Paused | Pause đã được xác nhận ở control plane và các regional controller | Giữ trạng thái hiện tại, chờ điều tra hoặc quyết định |
| PauseUnconfirmed | Có region/controller chưa xác nhận hoặc còn command chưa rõ kết quả | Giữ scheduler bị khóa, cảnh báo owner và tiếp tục reconcile; không tuyên bố pause hoàn tất |
| Resuming | Đang kiểm tra gate và khôi phục điều phối | Chỉ resume target được phép theo wave |
| Rolling back | Đang đưa phạm vi được chọn về phiên bản an toàn | Không promotion release mới |
| Completed | Các target đã có disposition hợp lệ và campaign kết thúc | Chỉ đọc release record |
| Aborted | Campaign bị hủy; không tiếp tục release này | Không tự khởi chạy lại |

`Pausing` và `Paused` phải khác nhau. Khi mới nhận lệnh, có thể còn worker đang gửi command hoặc regional controller chưa nhận trạng thái mới. Chỉ báo `Paused` sau khi hệ thống xác nhận không còn thao tác promotion mới có thể bắt đầu.

### 2.2. Trạng thái từng region/target

Mỗi region có thể có target ở các trạng thái khác nhau:

- `NotStarted`: chưa bắt đầu.
- `Preflight`: đang kiểm tra trước release.
- `Deploying`: đang tạo hoặc cập nhật workload.
- `Verifying`: đang chờ health check, smoke test hoặc bake time.
- `Promotable`: đã đạt gate nhưng chưa được promotion.
- `Completed`: đã đạt target version.
- `Paused`: bị dừng bởi campaign hoặc region policy.
- `Failed`: rollout thất bại.
- `RollingBack`: đang rollback.
- `RolledBack`: đã xác nhận trạng thái an toàn trước đó.
- `Deferred`: bị hoãn theo lịch hoặc policy.

Khi campaign pause, không nên ghi đè mọi trạng thái region thành cùng một giá trị. Giữ lại trạng thái trước pause để biết target nào đã hoàn tất, target nào đang chạy và target nào chưa bắt đầu. Có thể lưu `paused_from_state` hoặc event history để khôi phục chính xác.

### 2.3. Lưu nguyên nhân, phạm vi và phiên bản trạng thái

Một pause record nên có:

| Trường | Mục đích |
|---|---|
| `campaign_id` | Campaign bị pause |
| `release_id` / `artifact_digest` | Release và artifact liên quan |
| `pause_id` | ID duy nhất cho thao tác pause |
| `reason_code` | Regional health, SLO breach, data risk, telemetry loss hoặc manual |
| `trigger_region` | Region phát hiện sự cố đầu tiên |
| `affected_regions` | Phạm vi đang nghi bị ảnh hưởng |
| `trigger_evidence` | Incident ID, metric window, alert hoặc change record |
| `requested_by` | Automation hoặc người ra lệnh |
| `requested_at` | Thời điểm nhận yêu cầu |
| `campaign_generation` | Version trạng thái để chống lệnh cũ ghi đè |
| `regional_acknowledgements` | Region/controller đã xác nhận pause |
| `resume_conditions` | Điều kiện cần đạt để tiếp tục |
| `decision_owner` | Incident commander/release authority |

Không đưa token, secret hoặc payload chứa dữ liệu nhạy cảm vào pause record. Chỉ lưu reference tới hệ thống incident và metric có quyền truy cập phù hợp.

## 3. Thiết kế trigger phát hiện sự cố ở một region

### 3.1. Dùng nhiều lớp tín hiệu

Không nên pause toàn campaign chỉ vì một health check đơn lẻ chập chờn. Trigger cần kết hợp tín hiệu kỹ thuật, nghiệp vụ, dependency và độ tin cậy của telemetry.

| Nhóm tín hiệu | Ví dụ | Ý nghĩa |
|---|---|---|
| Workload health | Pod crash loop, readiness fail, instance unhealthy | Candidate không sẵn sàng phục vụ |
| Traffic | 5xx, timeout, reset, request drop | Request bị ảnh hưởng sau cutover |
| Latency | p95/p99 tăng so với baseline cùng region | Hiệu năng suy giảm |
| Business | Thanh toán thất bại, checkout completion giảm, đơn hàng trùng | Regression ảnh hưởng người dùng |
| Dependency | DB connection/lock, replication lag, queue lag, upstream error | Lỗi có thể lan qua hệ thống dùng chung |
| Data integrity | Schema mismatch, event decode failure, replication conflict | Nguy cơ sai lệch hoặc mất dữ liệu |
| Observability | Metrics/log/trace mất hoặc stale | Không đủ bằng chứng để tiếp tục an toàn |
| Capacity | CPU/memory saturation, quota, node pressure | Region không đủ năng lực cho rollout hoặc rollback |

### 3.2. Trigger cần có cửa sổ và ngưỡng

Một rule nên định nghĩa:

- Metric và nguồn dữ liệu.
- Region, release, version và target được lọc.
- Baseline và ngưỡng tuyệt đối/tương đối.
- Cửa sổ quan sát và số lần vi phạm liên tiếp.
- Số request/giao dịch tối thiểu.
- Mức độ nghiêm trọng và hành động: alert, hold region hoặc pause campaign.
- Điều kiện clear và người có quyền resume.

Ví dụ policy minh họa:

```yaml
regionalGuardrails:
  - name: candidate-5xx
    scope: region
    window: 5m
    minRequests: 500
    condition: candidate_5xx_rate > 2 * stable_5xx_rate
    consecutiveWindows: 2
    action: pause-campaign
  - name: checkout-success
    scope: region
    window: 10m
    minTransactions: 200
    condition: checkout_success_rate < business_slo_floor
    consecutiveWindows: 1
    action: pause-campaign
  - name: telemetry-stale
    scope: region
    window: 3m
    condition: critical_metrics_stale == true
    action: hold-region-and-alert
```

Đây là policy khái niệm, không phải cú pháp chuẩn của Kubernetes hay cloud provider. Các ngưỡng phải lấy từ SLO và baseline thật. Không dùng `2 * stable_5xx_rate` khi baseline bằng 0 mà chưa định nghĩa ngưỡng tuyệt đối tối thiểu; cần xử lý mẫu nhỏ và metric không có dữ liệu.

### 3.3. Phân biệt lỗi release với lỗi vùng độc lập

Một region có thể gặp sự cố không liên quan đến release, ví dụ mất kết nối nhà cung cấp mạng hoặc sự cố cloud control plane. Orchestrator nên thu thập:

- Candidate và stable có cùng bị ảnh hưởng không?
- Region khác chạy cùng release có biểu hiện tương tự không?
- Region đang lỗi có dùng dependency hoặc hạ tầng riêng không?
- Sự cố bắt đầu trước hay sau khi target version được promotion?
- Metric nào có thay đổi tương quan với rollout?

Khi chưa đủ bằng chứng, pause campaign là biện pháp giảm rủi ro hợp lý nếu tiếp tục có thể mở rộng blast radius. Sau khi phân loại, release authority có thể giữ pause toàn cục hoặc thu hẹp thành hold ở region bị ảnh hưởng.

### 3.4. Chống false positive và alert storm

Để tránh pause do nhiễu:

- Dùng cửa sổ đủ dài và số mẫu tối thiểu.
- Kết hợp metric kỹ thuật với metric nghiệp vụ cho luồng quan trọng.
- Loại trừ maintenance đã lên lịch hoặc sự cố đã biết nếu policy cho phép.
- Gộp alert cùng nguyên nhân thành một incident/pause event.
- Dùng hysteresis: ngưỡng kích hoạt và điều kiện phục hồi khác nhau.
- Không tự resume chỉ vì alert tự clear; cần đánh giá nguyên nhân và điều kiện resume.

Với lỗi nghiêm trọng như corruption, security exposure hoặc giao dịch sai, không chờ nhiều cửa sổ chỉ để giảm false positive. Cần định nghĩa trigger khẩn cấp có thể pause ngay và thông báo incident commander.

## 4. Pause toàn campaign diễn ra như thế nào?

### 4.1. Trình tự điều phối

Một luồng pause an toàn có thể thực hiện theo thứ tự:

1. **Nhận trigger.** Alert hoặc người có quyền tạo pause request gắn với campaign và evidence.
2. **Ghi trạng thái nguyên tử.** Control plane đổi campaign từ `Running` sang `Pausing`, tăng generation và ghi pause ID.
3. **Chặn command mới.** Scheduler không tạo target mới, không mở wave mới và không promotion candidate.
4. **Hủy hoặc giữ command đang chờ.** Command chưa bắt đầu được đánh dấu canceled/held; command đã gửi cần kiểm tra trạng thái thực tế trước khi retry.
5. **Thông báo regional controller.** Gửi pause event tới tất cả region trong campaign, kể cả region chưa bắt đầu.
6. **Xác nhận từng region.** Controller ghi nhận generation mới, dừng bước tiến tiếp theo và báo trạng thái target/in-flight.
7. **Xử lý thao tác đang chạy.** Cho phép thao tác an toàn hoàn tất hoặc dừng tại checkpoint; không cắt ngang migration/transaction tùy tiện.
8. **Tổng hợp acknowledgements.** Ghi region đã xác nhận, region unreachable và target chưa rõ trạng thái.
9. **Đánh dấu `Paused`.** Chỉ khi policy xác định các controller đã chặn promotion; nếu có region không liên lạc được, giữ `Pausing`/`PauseUnconfirmed` và cảnh báo rõ.
10. **Mở incident workflow.** Gắn owner, runbook, evidence và điều kiện quyết định resume/rollback.

### 4.2. Sơ đồ trình tự

```mermaid
sequenceDiagram
    participant M as Regional monitor
    participant C as Campaign control plane
    participant Q as Release scheduler
    participant R1 as Controller region A
    participant R2 as Controller region B
    participant I as Incident commander
    M->>C: Trigger regional incident
    C->>C: CAS Running -> Pausing; generation++
    C->>Q: Block new target/promotion commands
    C->>R1: Pause(campaign, generation)
    C->>R2: Pause(campaign, generation)
    R1->>R1: Stop next step; inspect in-flight work
    R2->>R2: Stop next step; inspect in-flight work
    R1-->>C: Ack + target states
    R2-->>C: Ack + target states
    C->>C: Reconcile acknowledgements
    C-->>I: Campaign paused / pause unconfirmed + evidence
    I->>C: Decide investigate, resume or rollback
```

Nếu region B mất kết nối đúng lúc pause, control plane không thể giả định B đã dừng. Cần giữ trạng thái chưa xác nhận, chặn các command mới ở phía control plane và dùng lease/fencing generation để regional controller không thể thực hiện lệnh cũ sau khi kết nối trở lại.

### 4.3. Pause phải idempotent

Alert có thể gửi lặp, nhiều region có thể phát hiện cùng sự cố hoặc người vận hành có thể bấm pause nhiều lần. Với cùng campaign generation/pause ID, thao tác lặp phải đưa hệ thống về cùng trạng thái mà không tạo side effect mới.

Các biện pháp:

- Dùng `pause_id` duy nhất và idempotency key cho command.
- Dùng compare-and-swap (CAS) hoặc transaction để đổi campaign state.
- Tăng generation/fencing token mỗi khi trạng thái campaign thay đổi có ý nghĩa.
- Regional controller từ chối command có generation cũ hơn trạng thái đã áp dụng.
- Lưu event log để khôi phục sau restart và audit.

Ghi campaign state và sự kiện pause vào transactional outbox trong cùng transaction nếu control plane dùng database. Publisher có thể gửi event nhiều lần; regional controller xử lý idempotent theo `pause_id` và generation. Như vậy, restart sau khi ghi `Pausing` không làm mất lệnh pause trước khi event được phát.

Không dùng timestamp client làm thứ tự duy nhất cho các command phân tán; đồng hồ các region có thể lệch nhau.

## 5. Xử lý thao tác đang chạy khi pause

Pause không nên cắt ngang mọi tiến trình giống nhau. Cần phân loại thao tác theo khả năng dừng an toàn.

| Thao tác | Hành động khi campaign pause | Lý do |
|---|---|---|
| Target chưa bắt đầu | Không khởi chạy | Tránh mở rộng blast radius |
| Pod đang tạo, chưa nhận traffic | Có thể giữ candidate ở trạng thái hiện tại hoặc dừng theo policy | Tránh tiếp tục promotion nhưng vẫn giữ thông tin để điều tra |
| Canary đang nhận một phần traffic | Giữ weight hiện tại hoặc đưa về stable theo mức độ sự cố | Quyết định traffic là hành động riêng, không mặc định từ pause |
| Blue-Green đã tạo green nhưng chưa cutover | Giữ green không nhận traffic và chờ quyết định | Có thể bảo toàn artifact để điều tra |
| Migration chưa bắt đầu | Chặn migration mới | Tránh thay đổi schema ngoài kế hoạch |
| Migration đang chạy | Chỉ dừng tại checkpoint an toàn hoặc hoàn tất bước nguyên tử theo runbook | Cắt ngang có thể làm schema/data ở trạng thái không nhất quán |
| Drain/termination đang diễn ra | Cho hoàn tất trong giới hạn an toàn | Tránh request/job bị cắt giữa chừng |
| Backup/snapshot | Cho hoàn tất nếu cần để bảo vệ dữ liệu, hoặc dừng theo chính sách nhất quán | Không để backup dở dang bị hiểu nhầm là hợp lệ |
| Job đối soát hoặc backfill | Pause tại checkpoint, lưu tiến độ và lease | Tránh chạy trùng hoặc mất tiến độ |

### 5.1. Không nhầm pause campaign với giảm traffic

Khi một region phát hiện lỗi, có thể cần giảm traffic hoặc failover khỏi region đó. Đây là thao tác bảo vệ dịch vụ, được điều khiển bởi routing/traffic management và incident runbook. Pause campaign chỉ dừng tiến độ phát hành.

Ví dụ:

- Region A có candidate lỗi nhưng stable vẫn khỏe: giữ hoặc đưa traffic candidate về stable ở A; pause toàn campaign để không mở rộng release.
- Region A mất toàn bộ hạ tầng: thực hiện failover traffic theo runbook; pause campaign để các region khác không nâng cấp thêm.
- Region A có lỗi dữ liệu: giữ traffic và ghi write theo quy trình bảo toàn dữ liệu; có thể cần hạn chế thao tác ghi hoặc chuyển sang chế độ bảo trì theo incident commander.

Không tự động chuyển traffic toàn cầu chỉ vì campaign pause. Failover có thể làm region còn lại quá tải hoặc vi phạm data residency; cần capacity và consistency check trước.

### 5.2. Quản lý lệnh đã gửi nhưng chưa nhận kết quả

Trong hệ thống phân tán, control plane có thể gửi command rồi timeout trước khi nhận response. Không biết command đã chạy hay chưa không đồng nghĩa command thất bại.

Khi pause:

1. Đánh dấu command ở trạng thái `OutcomeUnknown` nếu chưa có xác nhận.
2. Query trạng thái thực tế từ regional controller hoặc target.
3. Dùng command ID và generation để xác định command có còn hợp lệ không.
4. Không gửi lại một migration hoặc thao tác không idempotent khi chưa xác minh kết quả lần đầu.
5. Ghi trạng thái cuối cùng trước khi cho phép resume.

## 6. Thiết kế control plane cho pause đa vùng

### 6.1. Control plane là nguồn quyết định campaign

Control plane quản lý campaign state, release policy và lệnh promotion. Regional controller thực hiện thao tác trong region theo state/generation đã nhận.

Một thiết kế đáng tin cậy cần:

- Lưu campaign state bền vững, có transaction hoặc CAS.
- Phát event qua durable queue/outbox để không mất pause khi control plane restart.
- Regional controller định kỳ reconcile với desired state, không chỉ chờ một webhook duy nhất.
- Có heartbeat/lease để nhận diện controller không còn kết nối.
- Dùng generation/fencing token để ngăn command cũ được thực hiện sau pause.
- Lưu acknowledgements và trạng thái target để điều tra.
- Có cơ chế xử lý region offline và khi controller reconnect.

### 6.2. Fail-safe khi control plane không truy cập được

Nếu region không thể liên lạc control plane, regional controller cần policy rõ:

- Không tự bắt đầu wave mới dựa trên command cũ đã hết lease.
- Không promotion khi không thể xác minh campaign generation hiện hành.
- Có thể tiếp tục phục vụ workload đang chạy bình thường.
- Giữ trạng thái rollout tại bước an toàn gần nhất.
- Khi reconnect, tải campaign state mới nhất và reconcile trước khi thực hiện bất kỳ command nào.

Với command có thể thay đổi trạng thái quan trọng, không chỉ kiểm tra generation lúc nhận lệnh. Controller cần lease hoặc fencing token có hiệu lực giới hạn; thao tác promotion phải kiểm tra lease/generation còn hợp lệ ngay trước khi commit. Điều này giảm nguy cơ một command đã nhận trước pause tiếp tục thực hiện sau khi lease hết hạn hoặc generation đã đổi.

Không nên để controller mặc định tiếp tục promotion vô hạn khi mất kết nối control plane. Ngược lại, cũng không nên tự dừng mọi workload đang phục vụ vì control plane tạm thời mất kết nối. Desired state cho release và trạng thái phục vụ ứng dụng phải được quản lý riêng.

### 6.3. Eventual consistency và xác nhận pause

Pause event có thể đến các region ở thời điểm khác nhau. Vì vậy, trạng thái campaign có thể trải qua:

- `Pausing`: control plane đã chặn lệnh mới, đang chờ regional acknowledgement.
- `Paused`: mọi controller có thể tiếp cận đã xác nhận và các region unreachable được xử lý theo policy.
- `PauseUnconfirmed`: có region chưa xác nhận; campaign vẫn bị chặn promotion ở control plane, nhưng cần xử lý trạng thái chưa rõ tại region đó.

Không báo cáo `Paused` hoàn toàn nếu có region có thể tiếp tục thực hiện lệnh cũ. Nếu một region bị cô lập mạng, có thể cần chặn quyền triển khai tại credential/lease layer hoặc chờ controller phục hồi để xác minh.

## 7. Quyết định resume sau sự cố

Resume không chỉ là đổi `paused=false`. Trước khi mở lại campaign, phải biết nguyên nhân, phạm vi ảnh hưởng và trạng thái của từng region.

### 7.1. Điều kiện bắt buộc

- Incident có owner và trạng thái điều tra rõ.
- Region kích hoạt pause đã phục hồi hoặc được loại khỏi campaign có chủ đích.
- Candidate artifact và config đã được xác nhận an toàn; nếu có thay đổi phải tạo release revision mới.
- Health, SLO và metric nghiệp vụ ổn định qua cửa sổ quan sát phù hợp.
- Dependency, capacity, replication lag và queue backlog nằm trong ngưỡng.
- Migration và thao tác đang chạy đã có trạng thái cuối; không còn outcome unknown.
- Regional controllers đã reconcile campaign generation mới.
- Release authority/incident commander phê duyệt resume.

### 7.2. Resume toàn bộ hay theo region?

| Quyết định | Khi phù hợp | Điều kiện |
|---|---|---|
| Resume toàn campaign | Lỗi được xác định, khắc phục chung và mọi region đều đủ điều kiện | Tất cả gate và compatibility đạt |
| Resume một số region | Sự cố cô lập, các region còn lại độc lập và không chia sẻ dependency bị ảnh hưởng | Có phân tích blast radius và phê duyệt rõ |
| Giữ một region paused | Region đó còn incident, thiếu capacity hoặc chờ maintenance | Campaign policy cho phép loại region khỏi wave |
| Tạo campaign revision mới | Artifact/config đã sửa hoặc thứ tự triển khai thay đổi | Release record mới, gate và compatibility được chạy lại |
| Abort campaign | Không thể tiếp tục an toàn hoặc release bị thay thế | Ghi disposition cho mọi target và tạo campaign mới nếu cần |

### 7.3. Resume theo checkpoint, không chạy lại mù quáng

Trước resume, tạo snapshot trạng thái:

- Region nào đã hoàn tất target version.
- Region nào đang chạy candidate nhưng chưa promotion.
- Region nào đang giữ traffic stable/candidate ở tỷ lệ nào.
- Migration nào đã commit và schema version hiện tại.
- Target nào chưa bắt đầu.
- Command nào có outcome unknown.
- Region nào unreachable hoặc đang ở maintenance.

Resume từ checkpoint đã xác minh. Không chạy lại toàn bộ campaign từ đầu nếu một số region đã hoàn tất; điều đó có thể lặp migration, phát event trùng hoặc làm mất trạng thái rollout.

### 7.4. Thứ tự resume an toàn

1. Xác minh region trigger đã ổn định hoặc được loại khỏi campaign.
2. Reconcile các region đã hoàn tất để xác nhận phiên bản và schema.
3. Chạy lại preflight cho region đang dở dang.
4. Chọn một region canary/resume nhỏ có workload đại diện.
5. Theo dõi health, business metric và dependency qua bake window.
6. Promotion theo wave nhỏ; không khôi phục ngay concurrency tối đa cũ.
7. Mở rộng sang các region còn lại khi gate đạt.

## 8. Khi nào pause nên dẫn đến rollback?

Pause bảo toàn trạng thái, rollback đưa workload hoặc traffic về trạng thái trước. Không phải mọi pause đều cần rollback.

### 8.1. Ma trận quyết định

| Tình huống | Hành động ban đầu | Quyết định tiếp theo |
|---|---|---|
| Metric nhiễu, chưa đủ mẫu | Pause/hold và điều tra telemetry | Resume khi có đủ dữ liệu và gate đạt |
| Một region lỗi do hạ tầng độc lập, stable vẫn phục vụ | Pause campaign, giữ region lỗi | Resume region khỏe nếu độc lập; region lỗi theo incident plan |
| Candidate gây regression có thể tái hiện | Pause campaign và giới hạn traffic candidate ở region lỗi | Rollback candidate trong phạm vi bị ảnh hưởng; đánh giá các region khác |
| Migration làm schema không tương thích | Pause campaign, bảo vệ dữ liệu | Roll-forward hoặc migration bù trừ; không rollback binary mù quáng |
| Artifact có lỗi bảo mật nghiêm trọng | Pause campaign ngay | Abort release, tạo artifact đã vá và campaign mới |
| Dependency dùng chung quá tải | Pause campaign, giảm tải theo runbook | Khôi phục dependency rồi đánh giá resume hoặc rollback |
| Một region mất dữ liệu hoặc replication conflict | Pause campaign và bảo vệ write path | Thực hiện data recovery/consistency procedure trước mọi promotion |

### 8.2. Rollback theo phạm vi

Rollback có thể ở cấp:

- Một target hoặc tenant nếu lỗi do cấu hình riêng.
- Một region nếu lỗi chỉ ảnh hưởng region đó và dữ liệu cho phép.
- Tất cả region đã nhận release nếu regression chung.
- Không rollback binary mà thực hiện roll-forward hoặc data repair nếu schema/side effect không thể đảo ngược.

Các region chưa nâng cấp không cần rollback. Tuy nhiên, chúng phải tiếp tục nhận control plane/config/event tương thích với phiên bản hiện tại.

### 8.3. Tương thích dữ liệu và replication

Trong kiến trúc multi-region, dữ liệu có thể dùng active-active, active-passive, database per region hoặc replication bất đồng bộ. Trước rollback/resume, xác định:

- Schema version và migration đã áp dụng ở từng region.
- Replication lag và conflict chưa được giải quyết.
- Event/message phát ra bởi phiên bản mới có được consumer cũ hiểu không.
- Request đã commit ở region lỗi có được replicate hoặc cần reconcile không.
- Idempotency, deduplication và fencing token có ngăn ghi trùng khi failover không.
- Có yêu cầu data residency khiến không thể chuyển dữ liệu sang region khác không.

Không coi việc chuyển traffic về region khỏe là khôi phục dữ liệu. Routing và data recovery là hai quy trình riêng.

## 9. Ví dụ policy pause và orchestration

Ví dụ dưới đây là cấu trúc khái niệm cho release orchestrator:

```yaml
campaign:
  id: payments-2026-11
  generation: 42
  state: running
  artifactDigest: "sha256:VERIFIED_DIGEST"
  pausePolicy:
    onCriticalRegionalIncident: pause-all
    onTelemetryLoss: hold-region-and-alert
    requireRegionalAck: true
    acknowledgementTimeout: 90s
    staleCommandPolicy: reject-by-generation
  resumePolicy:
    requireIncidentOwner: true
    requireReleaseApproval: true
    restartAtVerifiedCheckpoint: true
    maxConcurrentRegionsAfterResume: 1
  regions:
    - name: ap-southeast-1
      state: completed
    - name: eu-west-1
      state: paused
      pausedFromState: verifying
    - name: us-east-1
      state: not-started
```

Các field này chỉ mô tả policy mong muốn, không phải schema Kubernetes chuẩn. Cần triển khai transaction/state store, command queue, controller reconcile và audit phù hợp. Placeholder digest phải được thay bằng artifact digest đã xác minh.

### 9.1. Pseudocode cho pause idempotent

```text
pause_campaign(campaign_id, pause_id, reason, evidence):
    campaign = load_campaign_for_update(campaign_id)

    if pause_id already recorded:
        return current_pause_status(campaign_id, pause_id)

    if campaign.state in [completed, aborted]:
        return reject_with_terminal_state()

    if campaign.state == running:
        campaign.generation += 1
        campaign.state = pausing
        campaign.pause_id = pause_id
        campaign.pause_reason = reason
        campaign.pause_evidence = evidence.reference
        persist_atomically(campaign)

    block_new_scheduling(campaign_id, campaign.generation)
    publish_durable_pause_event(campaign_id, campaign.generation, pause_id)
    return pausing
```

Regional controller khi nhận event:

```text
reconcile_campaign(campaign_id, generation):
    desired = read_authoritative_campaign_state(campaign_id)

    if generation < desired.generation:
        reject_stale_command()

    if desired.state in [pausing, paused, aborted]:
        stop_new_targets_and_promotions()
        inspect_in_flight_operations()
        persist_regional_checkpoint()
        acknowledge_pause(desired.generation, regional_state)
```

Đây là pseudocode, cần bổ sung xử lý lỗi store/queue, retry, lease, transaction boundary và quyền truy cập. `block_new_scheduling` phải có hiệu lực ngay ở control plane; regional acknowledgement dùng để xác nhận trạng thái thực tế ở từng vùng.

## 10. Áp dụng trên Kubernetes và cloud

### 10.1. Kubernetes

Kubernetes Deployment controller không có một resource chuẩn tên “multi-region campaign pause”. Pause campaign thường do hệ thống GitOps, CI/CD, Argo Rollouts orchestration, fleet manager hoặc custom release controller quản lý.

Ở cấp workload, có thể dùng cơ chế tương ứng:

- Argo Rollouts có thể pause một Rollout hoặc chờ promotion; thao tác ở một cluster không tự pause các Rollout ở cluster khác.
- GitOps có thể ngăn đồng bộ revision mới hoặc giữ promotion, nhưng phải kiểm tra controller có tiếp tục reconcile desired state cũ hay không.
- Một fleet controller có thể ghi campaign state rồi phát lệnh đến từng cluster.
- Regional controller nên từ chối promotion nếu campaign generation đã cũ hoặc state không còn là Running.

Lệnh minh họa để quan sát từng cluster/namespace:

```bash
kubectl -n prod get deployments
kubectl -n prod get rollouts.argoproj.io
kubectl -n prod get pods -o wide
kubectl -n prod get events --sort-by=.lastTimestamp
kubectl -n prod rollout status deployment/payments-api
```

Các lệnh trên chỉ đọc trạng thái. Không có một lệnh `kubectl pause all regions` tiêu chuẩn; lệnh pause phụ thuộc release controller và phải được gọi qua cơ chế fleet đã thiết kế. Trước khi chạy thao tác thay đổi, xác minh context/cluster, campaign ID và phạm vi.

### 10.2. Cloud và nhiều cluster

Trong cloud, campaign có thể điều phối deployment group, target group, cluster hoặc region qua API của nhà cung cấp. Cần tách:

- Trạng thái release campaign ở cấp control plane.
- Trạng thái deployment của từng region.
- Trạng thái routing/failover của traffic.
- Trạng thái database replication và migration.

Pause campaign phải dừng scheduler hoặc deployment orchestration. Nó không nhất thiết dừng health check, autoscaling hoặc traffic failover. Các hệ thống này có thể tiếp tục hoạt động để giữ service khỏe, theo policy riêng.

### 10.3. Control plane đa vùng

Nếu control plane chỉ tồn tại ở một region và region đó gặp sự cố, hệ thống có thể không phát được pause event. Nên có durable state và khả năng regional controller tự reconcile khi kết nối trở lại. Với yêu cầu cao, thiết kế control plane có quorum/leader election hoặc endpoint điều khiển dự phòng; nhưng phải tránh hai control plane cùng phát lệnh promotion xung đột.

Một cơ chế pause an toàn nên fail closed đối với **promotion mới** khi không xác minh được generation, nhưng fail safe đối với **workload đang phục vụ** bằng cách giữ desired state hiện tại. Không dùng mất kết nối control plane làm lý do tự động tắt toàn bộ service.

## 11. Runbook sự cố: một region phát hiện regression

Giả sử release `payments-2026-11` đang rollout theo thứ tự APAC → EU → US. APAC đã hoàn tất, EU đang ở bước Canary 10%, US chưa bắt đầu. EU phát hiện tỷ lệ thanh toán thất bại tăng vượt guardrail.

### 11.1. Phản ứng ban đầu

1. Alert tạo incident và pause request cho campaign.
2. Control plane đổi state `Running` sang `Pausing`, tăng generation và chặn US chưa bắt đầu.
3. EU dừng promotion; giữ hoặc giảm traffic candidate theo incident runbook.
4. APAC giữ phiên bản đã hoàn tất, không tự rollback nếu chưa có bằng chứng regression.
5. Regional controller của cả ba vùng xác nhận trạng thái và in-flight operation.
6. Incident commander kiểm tra metric theo version, dependency, payment provider, schema và event.

### 11.2. Điều tra và quyết định

Nếu lỗi chỉ do payment provider ở EU, không liên quan release:

- Giữ campaign pause cho đến khi dependency ổn định.
- Có thể resume APAC/US theo quyết định nếu các region độc lập và không dùng chung dependency lỗi.
- EU vẫn ở trạng thái paused hoặc được đưa về stable theo runbook.

Nếu lỗi do code mới xử lý payment sai ở mọi region:

- Giữ campaign paused.
- Rollback candidate ở EU và đánh giá release đã hoàn tất ở APAC.
- Nếu APAC có cùng exposure, rollback APAC theo phạm vi được duyệt.
- US chưa bắt đầu nên giữ ở phiên bản cũ.
- Tạo artifact đã sửa và campaign revision mới sau khi kiểm thử.

### 11.3. Resume có kiểm soát

Sau khi khắc phục:

1. Xác minh nguyên nhân và biện pháp sửa đã được review.
2. Kiểm tra data consistency, payment reconciliation và event backlog.
3. Reconcile trạng thái APAC/EU/US với campaign generation mới.
4. Chạy lại preflight và smoke test ở EU.
5. Resume một region nhỏ hoặc một wave có thể quan sát.
6. Theo dõi metric nghiệp vụ và technical guardrails qua bake window.
7. Chỉ mở US hoặc wave kế tiếp khi release authority phê duyệt.

Không tự động resume toàn campaign khi alert clear. Cần xác nhận lỗi đã được giải quyết, dữ liệu đã đối soát và các controller không còn command cũ.

## 12. Quan sát và audit chiến dịch bị pause

Dashboard cần trả lời được: campaign nào bị pause, region nào kích hoạt, vùng nào đã xác nhận, target nào đang chạy, command nào chưa rõ kết quả và ai đang chịu trách nhiệm.

Metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| `campaign_state{campaign}` | Trạng thái tổng thể của campaign |
| `campaign_pause_total{reason,trigger_region}` | Số lần pause theo nguyên nhân và vùng |
| `campaign_pause_ack_total{region,state}` | Số regional controller đã xác nhận |
| `campaign_pause_ack_latency_seconds` | Thời gian từ request đến acknowledgement |
| `campaign_unconfirmed_regions` | Số region chưa xác nhận pause |
| `campaign_inflight_operations{region,type}` | Thao tác còn chạy hoặc chưa rõ kết quả |
| `campaign_resume_total{scope}` | Số lần resume toàn cục hoặc theo vùng |
| `campaign_rollback_total{scope,reason}` | Rollback theo phạm vi và nguyên nhân |
| `regional_release_state{region,state}` | Trạng thái rollout từng region |

Tránh đưa tenant ID, request ID hoặc campaign ID không giới hạn vào metric label gây cardinality cao. Dùng log/event store để tra cứu chi tiết; metric nên giữ các chiều có giới hạn như region, state và reason.

Pause event cần audit:

- Ai/automation đã kích hoạt và dựa trên evidence nào.
- State/generation trước và sau pause.
- Region đã ack, region unreachable và thời gian ack.
- In-flight operation đã hoàn tất, dừng hay chưa rõ kết quả.
- Quyết định hold, resume, abort hoặc rollback và người phê duyệt.
- Thời điểm campaign tiếp tục và wave/target đầu tiên sau resume.

## 13. Bài thực hành: pause campaign khi một region lỗi

Thực hiện trong staging với ít nhất ba region giả lập hoặc ba cluster độc lập. Dùng release thử nghiệm và dữ liệu không quan trọng; không pause campaign production.

1. **Dựng campaign.** Tạo release có ba region, mỗi vùng có target state, release controller và health metric riêng.
2. **Thiết lập wave.** Cho region A hoàn tất, region B đang Canary, region C ở trạng thái NotStarted.
3. **Cấu hình trigger.** Đặt guardrail theo 5xx, latency, metric nghiệp vụ và telemetry freshness; kiểm tra min sample và cửa sổ.
4. **Tạo incident tại B.** Làm candidate tăng lỗi có kiểm soát; xác minh trigger gửi pause request một lần dù alert lặp.
5. **Kiểm tra campaign state.** Xác minh state chuyển Running → Pausing → Paused, generation tăng và scheduler không bắt đầu C.
6. **Kiểm tra in-flight.** Tạo một deployment command đang chờ, một thao tác đã chạy và một migration lab có checkpoint; xác minh mỗi loại được xử lý đúng policy.
7. **Mất kết nối một controller.** Cho region C hoặc A mất kết nối trong lúc pause; xác minh trạng thái là unconfirmed, không báo Paused hoàn toàn khi chưa đủ acknowledgement.
8. **Gửi command cũ.** Thử phát lại promotion với generation cũ; xác minh regional controller từ chối.
9. **Phân tích phạm vi.** Xác định lỗi cục bộ hay regression chung; quyết định giữ toàn campaign, loại một region hoặc rollback candidate.
10. **Resume.** Khôi phục controller, reconcile checkpoint và resume một region theo wave nhỏ; không chạy lại thao tác đã commit.
11. **Đối soát.** Xác minh schema, event, queue, replication và business metric sau resume/rollback.
12. **Báo cáo.** Ghi thời gian phát hiện, pause request, acknowledgement, thời gian dừng promotion, quyết định và thời gian phục hồi.

Bảng ghi nhận:

| Chỉ số | Kết quả |
|---|---|
| Campaign ID / release digest | … |
| Region kích hoạt trigger | … |
| Trigger metric và cửa sổ | … |
| Thời gian từ alert đến Pausing | … |
| Thời gian chặn scheduler | … |
| Thời gian acknowledgement từng region | … |
| Region chưa xác nhận và nguyên nhân | … |
| Target/operation đang chạy khi pause | … |
| Command cũ bị fencing từ chối | … |
| Schema/data/replication state | … |
| Quyết định hold/resume/rollback và scope | … |
| Region/wave đầu tiên sau resume | … |
| Thời gian phục hồi và kết quả business check | … |

**Tiêu chí hoàn thành:** người học chứng minh một sự cố ở một region có thể chặn promotion trên toàn campaign; các thao tác đang chạy được xử lý theo checkpoint; region mất kết nối không bị báo pause thành công giả; command cũ bị fencing; và resume/rollback bắt đầu từ trạng thái đã xác minh.

## 14. Checklist vận hành pause toàn campaign

- [ ] Campaign có state machine rõ: Running, Pausing, Paused, PauseUnconfirmed, Resuming, RollingBack, Completed và Aborted.
- [ ] Trạng thái từng region/target được lưu riêng và có checkpoint trước pause.
- [ ] Trigger có metric, baseline, cửa sổ, min sample và reason code.
- [ ] Có trigger khẩn cấp cho lỗi dữ liệu, bảo mật hoặc nghiệp vụ nghiêm trọng.
- [ ] Pause request có ID duy nhất, idempotency và audit evidence.
- [ ] Campaign state và pause event được ghi bền vững; event delivery có retry/idempotent (ví dụ transactional outbox).
- [ ] Control plane chặn scheduler/promotion ngay khi chuyển sang Pausing.
- [ ] Regional controller reconcile desired state và xác nhận acknowledgement.
- [ ] Có generation/fencing token để từ chối command cũ.
- [ ] Region unreachable được ghi là unconfirmed, không giả định đã pause.
- [ ] In-flight migration, deployment, drain và backup có chính sách dừng/checkpoint riêng.
- [ ] Pause campaign được tách khỏi traffic failover và stop service.
- [ ] Resume có owner, điều kiện sức khỏe, data consistency và phê duyệt.
- [ ] Rollback scope được chọn theo blast radius và compatibility.
- [ ] Có dashboard campaign/region, pause latency và in-flight operation.
- [ ] Đã diễn tập alert lặp, control plane mất kết nối, command stale và resume từ checkpoint.

**Nguyên tắc vận hành:** khi một region phát hiện sự cố có khả năng liên quan release, hãy chặn promotion mới trên toàn campaign trước, xác nhận trạng thái từng vùng và bảo toàn các thao tác đang chạy. Sau khi hiểu nguyên nhân, quyết định resume theo checkpoint, giữ riêng region lỗi hoặc rollback đúng phạm vi; không dùng một cờ pause để thay thế quản lý traffic, dữ liệu và trạng thái workload.
