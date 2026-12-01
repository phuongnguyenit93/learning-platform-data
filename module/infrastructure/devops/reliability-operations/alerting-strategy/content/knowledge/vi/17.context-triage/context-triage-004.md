# Đưa thay đổi triển khai và cấu hình gần đây vào bối cảnh

Khi một cảnh báo bắt đầu firing, một trong những câu hỏi đầu tiên của người trực thường là: “Gần đây hệ thống có thay đổi gì không?”. Một lần deploy, chỉnh cấu hình, bật feature flag, thay đổi hạ tầng hoặc migration dữ liệu có thể làm thay đổi hành vi dịch vụ ngay trước khi latency, error rate hay saturation tăng. Nếu không có lịch sử thay đổi đáng tin cậy, người trực phải tự hỏi nhiều đội, dò log rời rạc và mất thời gian ghép các mốc thời gian.

Thông tin thay đổi giúp thu hẹp phạm vi điều tra, nhưng thời điểm gần nhau không chứng minh quan hệ nhân quả. Một deploy diễn ra trước incident có thể chỉ trùng thời điểm với lỗi dependency, traffic tăng hoặc một sự cố hạ tầng độc lập. Hãy dùng change context để hình thành giả thuyết, rồi kiểm tra giả thuyết bằng phạm vi ảnh hưởng, phiên bản đang chạy, tín hiệu trước/sau thay đổi và bằng chứng từ logs, metrics, traces.

Sau bài học này, bạn có thể:

- Thu thập thay đổi gần đây từ CI/CD, GitOps, Kubernetes, cloud audit log, hệ thống cấu hình và feature flag.
- Chuẩn hóa change event thành timeline có timestamp, service, environment, version, actor và phạm vi.
- Liên kết alert với thay đổi có khả năng liên quan mà không kết luận nhân quả chỉ dựa trên thời gian.
- So sánh workload đã nhận thay đổi với workload chưa nhận thay đổi.
- Đánh giá blast radius, config drift, rollout, migration và thay đổi dependency.
- Quyết định khi nào nên pause rollout, disable feature flag, rollback hoặc tiếp tục điều tra.
- Ghi lại bằng chứng và quyết định để incident review có thể tái dựng được.

## 1. Vì sao lịch sử thay đổi quan trọng khi triage?

Một dịch vụ có thể suy giảm vì nhiều nguyên nhân: code mới, cấu hình sai, feature flag, thay đổi schema, node bị thay thế, dependency thay đổi, chứng chỉ hết hạn hoặc traffic bất thường. Những thay đổi này thường xảy ra qua nhiều hệ thống khác nhau.

Ví dụ:

~~~text
14:02  Deploy checkout v2.18.0 bắt đầu tại region A
14:04  25% pod chạy phiên bản mới
14:06  Error ratio checkout tăng từ 0.2% lên 4.8%
14:07  Alert CheckoutHigh5xx firing
14:08  Queue age bắt đầu tăng
14:10  Rollout tạm dừng
14:13  So sánh pod v2.18.0 và v2.17.4 cho thấy lỗi chỉ xuất hiện ở bản mới
~~~

Timeline này tạo một giả thuyết đáng kiểm tra: phiên bản mới có thể gây lỗi. Nếu cùng lúc database cũng có thay đổi failover, cần xem cả hai khả năng. Người trực nên biết chính xác pod nào đã nhận phiên bản mới, region nào bị ảnh hưởng và liệu lỗi có bắt đầu trước hay sau rollout.

### Change context trả lời những câu hỏi nào?

- Thay đổi nào xảy ra gần thời điểm alert bắt đầu?
- Thay đổi áp dụng cho service, cluster, region hay tenant nào?
- Thay đổi đã hoàn tất hay chỉ mới bắt đầu?
- Phiên bản nào đang chạy trên từng replica?
- Cấu hình hiệu lực trước và sau thay đổi khác nhau ở đâu?
- Có workload đối chứng chưa nhận thay đổi không?
- Có thay đổi nào khác cùng xảy ra ở dependency hoặc hạ tầng?
- Thay đổi có thể đảo ngược an toàn không?

Không nên chỉ hiển thị dòng “deploy vừa xảy ra”. Cần cung cấp đủ metadata để người trực xác định phạm vi và kiểm tra trạng thái thực tế.

## 2. Phân loại các thay đổi cần đưa vào timeline

Một change timeline hữu ích không chỉ chứa application deployment.

| Nhóm thay đổi | Ví dụ | Dữ liệu cần lưu |
|---|---|---|
| Application deployment | Release version, image digest, commit SHA, artifact. | Service, version cũ/mới, environment, rollout ID, thời điểm bắt đầu/kết thúc. |
| Configuration | Thay env var, ConfigMap, Helm values, runtime parameter. | Config revision, key đã đổi, nguồn thay đổi, phạm vi áp dụng; không lưu secret value. |
| Feature flag | Bật/tắt flag, đổi percentage hoặc targeting rule. | Flag key, revision, trạng thái trước/sau, audience hoặc region áp dụng. |
| Infrastructure | Thay node pool, instance type, network policy, load balancer hoặc autoscaling. | Resource ID, region/zone, operation, actor, trạng thái. |
| Dependency | Nâng version database, đổi endpoint, certificate hoặc provider setting. | Dependency, endpoint identity không nhạy cảm, revision, phạm vi. |
| Data/schema migration | Thêm index, đổi schema, backfill hoặc chuyển dữ liệu. | Migration ID, version, phase, tiến độ và khả năng tương thích. |
| Security/identity | Rotate certificate, policy, role hoặc secret reference. | Loại thay đổi, revision và phạm vi; không lưu credential. |
| Operational action | Restart, drain node, scale thủ công, failover. | Actor hoặc automation identity, lý do, resource và kết quả. |

### Deployment event và trạng thái thực tế

CI/CD ghi nhận một pipeline đã bắt đầu hoặc hoàn tất không nhất thiết chứng minh mọi replica đã chạy phiên bản mới. Có thể có rollout bị treo, pod cũ còn tồn tại, một region chưa được cập nhật hoặc một nhóm instance không nhận được artifact.

Hãy phân biệt:

- **Requested:** thay đổi đã được yêu cầu.
- **Started:** quá trình áp dụng đã bắt đầu.
- **Applied:** control plane hoặc công cụ triển khai báo đã áp dụng.
- **Observed:** workload hoặc hệ thống đích đã quan sát revision mới.
- **Completed:** rollout đạt điều kiện hoàn tất theo chính sách.
- **Failed/Rolled back:** thay đổi thất bại hoặc đã được đảo ngược.

Khi triage, trạng thái observed và version thực tế trên workload thường có giá trị hơn một thông báo pipeline “success”. Giữ cả event triển khai và trạng thái runtime để phát hiện drift.

## 3. Nguồn dữ liệu cho change context

Không có một nguồn duy nhất bao quát mọi loại thay đổi. Hãy kết hợp nguồn sự kiện có chủ sở hữu và thời gian đáng tin cậy.

| Nguồn | Thông tin hữu ích | Giới hạn cần lưu ý |
|---|---|---|
| CI/CD pipeline | Commit, artifact, image digest, rollout, actor, kết quả job. | Pipeline success chưa chứng minh runtime đã cập nhật đầy đủ. |
| GitOps controller | Git revision, sync status, drift và reconciliation. | Trạng thái desired khác với trạng thái thực tế nếu reconciliation lỗi hoặc bị chặn. |
| Kubernetes API/events | Deployment generation, ReplicaSet, pod image, rollout status, event. | Event có thể hết hạn; cần lưu trữ tập trung để tra cứu lịch sử dài hơn. |
| Cloud audit log | Ai thay đổi resource, API operation, thời điểm và resource scope. | Có thể cần quyền riêng và chuẩn hóa giữa nhiều provider. |
| Configuration management | Revision, diff, rollout và nguồn cấu hình. | Không đưa secret hoặc giá trị nhạy cảm vào event. |
| Feature flag platform | Flag revision, targeting, percentage và actor. | Cần phân biệt thay đổi cấu hình flag với số người dùng thực tế đã nhận flag. |
| Database migration tool | Migration ID, version, phase, thời gian và trạng thái. | Một migration có thể chạy lâu và ảnh hưởng dần theo tải. |
| Service catalog/change management | Owner, lịch bảo trì, change request và dependency. | Kế hoạch đã đăng ký không chứng minh thay đổi đã thực sự xảy ra. |

### Ưu tiên event có thể kiểm chứng

Một change event nên trỏ tới bản ghi gốc như pipeline run, Git commit, audit event hoặc migration execution. Không chỉ lưu một dòng text do người vận hành tự nhập nếu có thể liên kết tới nguồn sự thật.

Nếu có nhiều nguồn, giữ provenance: event đến từ CI/CD, GitOps, Kubernetes hay audit log. Khi dữ liệu mâu thuẫn, người trực biết cần kiểm tra nguồn nào.

## 4. Chuẩn hóa change event

Để truy vấn và hiển thị nhất quán, chuẩn hóa sự kiện thay đổi thành một schema chung. Ví dụ:

~~~yaml
change_id: deploy-checkout-2026-12-01-0142
change_type: application_deploy
service: checkout
environment: production
region: ap-southeast-1
cluster: prod-a
started_at: "2026-12-01T14:02:00Z"
completed_at: "2026-12-01T14:05:30Z"
actor_type: pipeline
actor_ref: release-bot
revision_before: "v2.17.4"
revision_after: "v2.18.0"
artifact_digest: "sha256:example"
rollout_status: completed
source_system: ci-cd
source_ref: "pipeline-run-78421"
~~~

Đây là dữ liệu minh họa. Trong hệ thống thật, dùng timezone thống nhất, ID duy nhất và link nguồn đã được kiểm soát truy cập.

### Trường nên có

- **change_id:** ID duy nhất để tham chiếu và chống ingest trùng.
- **change_type:** loại thay đổi theo danh mục hữu hạn.
- **service/component:** đối tượng chịu tác động.
- **environment:** production, staging hoặc môi trường tương ứng.
- **region/cluster/zone:** phạm vi áp dụng khi có.
- **started_at/completed_at:** thời điểm bắt đầu và kết thúc; không thay bằng một timestamp không rõ nghĩa.
- **actor:** người hoặc automation đã thực hiện, theo chính sách quyền riêng tư.
- **revision_before/after:** version, commit, config revision hoặc migration version.
- **status:** requested, started, applied, observed, completed, failed hoặc rolled_back.
- **source_system/source_ref:** nguồn gốc và liên kết tới bản ghi gốc.
- **impact_scope:** tỷ lệ rollout, tập workload hoặc nhóm người dùng bị áp dụng nếu được phép.

Không cần mọi loại change có đủ mọi trường. Dùng schema linh hoạt nhưng có trường bắt buộc theo change_type. Ví dụ, application deployment cần artifact version; feature flag cần flag revision và targeting; database migration cần migration ID và phase.

### Bảo vệ dữ liệu nhạy cảm

Change event không được trở thành kênh lưu bí mật:

- Không ghi giá trị secret, password, token, private key hoặc cookie.
- Không ghi nội dung cấu hình nhạy cảm; chỉ ghi key đã đổi, revision và trạng thái.
- Không đưa email, customer ID hoặc dữ liệu cá nhân vào labels của change event.
- Không nhúng credential hoặc signed token vào source_ref URL.
- Hạn chế actor identity theo chính sách và chỉ hiển thị chi tiết cho nhóm có quyền.

Đối với cấu hình, diff nên được lọc theo allowlist. Ví dụ có thể hiển thị “payment.timeout_ms: 1500 -> 500” nếu trường này không nhạy cảm, nhưng không hiển thị giá trị của secret hoặc connection string.

## 5. Xây dựng timeline thống nhất

Một timeline có ích phải kết hợp alert, change và tín hiệu sức khỏe trên cùng trục thời gian.

~~~text
14:00:00  Baseline checkout error ratio = 0.2%
14:02:00  Deployment checkout v2.18.0 started, region A
14:03:10  10% workload observed new image
14:04:40  Config revision cfg-318 applied to payment timeout
14:05:30  Deployment rollout completed
14:06:00  Checkout error ratio begins rising
14:07:00  CheckoutHigh5xx fires
14:08:20  PaymentProviderTimeout also fires
14:10:00  Rollout paused; 25% workload remains on new version
14:12:00  Error ratio is higher on new-version pods than old-version pods
14:15:00  Feature flag payment_fast_path disabled
14:18:00  Error ratio returns toward baseline
~~~

Timeline này cho thấy ít nhất hai thay đổi gần nhau: deployment và config revision. Cần kiểm tra cả hai trước khi quy kết nguyên nhân. Việc error ratio phục hồi sau khi tắt feature flag là bằng chứng hỗ trợ giả thuyết, nhưng cần kiểm tra xem traffic hoặc dependency có đồng thời thay đổi hay không.

### Đồng bộ thời gian

Để sắp xếp sự kiện chính xác:

- Lưu timestamp theo UTC hoặc một chuẩn thống nhất; hiển thị theo timezone người trực khi cần.
- Phân biệt event time với ingest time. Event có thể xảy ra trước nhưng đến hệ thống muộn.
- Theo dõi clock skew giữa pipeline, cluster, database và monitoring.
- Lưu started_at và completed_at cho thay đổi kéo dài.
- Không giả định timestamp của commit là thời điểm deploy.
- Nếu event không có thời điểm chính xác, đánh dấu độ tin cậy thay vì tự gán thời gian.

Một change event đến muộn vẫn có thể giải thích alert đã xảy ra trước đó. Đừng loại bỏ nó chỉ vì ingest timestamp mới hơn incident.

## 6. Xác định cửa sổ thay đổi cần xem xét

“Gần đây” phụ thuộc vào loại thay đổi và đặc tính dịch vụ.

| Loại thay đổi | Cửa sổ tra cứu khởi đầu | Lý do |
|---|---|---|
| Application rollout | Từ thời điểm bắt đầu rollout tới hiện tại; xem thêm phiên bản trước đó. | Tác động thường xuất hiện trong lúc hoặc ngay sau khi workload cập nhật. |
| Runtime config | Từ lúc áp dụng và trong khoảng hiệu lực của cấu hình. | Cấu hình có thể được reload muộn hoặc chỉ ảnh hưởng khi một nhánh code được thực thi. |
| Feature flag | Từ lần đổi targeting hoặc percentage; xem theo nhóm người dùng/region. | Tác động có thể chỉ xuất hiện khi một cohort nhận flag. |
| Database migration | Từ lúc migration bắt đầu đến khi hoàn tất và sau đó. | Lock, backfill, index build hoặc thay đổi query plan có thể gây tác động trễ. |
| Infrastructure change | Từ lúc resource operation bắt đầu đến khi workload ổn định. | Drain, reschedule, network convergence hoặc autoscaling có thể diễn ra theo giai đoạn. |
| Certificate/identity change | Xem trước thời điểm hiệu lực và sau khi client refresh/reconnect. | Cache và connection pool có thể trì hoãn thời điểm tác động. |

Các khoảng này là hướng dẫn điều tra, không phải ngưỡng cố định. Nếu incident kéo dài hoặc có tác động trễ, hãy mở rộng timeline theo vòng đời của thay đổi và thời gian cache/rollout.

## 7. Liên kết alert với thay đổi mà không kết luận vội

Thời gian gần nhau là điều kiện để xem xét, không phải bằng chứng đủ để rollback. Hãy đánh giá nhiều chiều.

### Các tín hiệu hỗ trợ giả thuyết

- Alert bắt đầu ngay sau khi thay đổi được áp dụng.
- Tác động chỉ xuất hiện trên workload, region hoặc cohort đã nhận thay đổi.
- Workload chưa nhận thay đổi vẫn ở baseline.
- Version/config mới có khác biệt liên quan trực tiếp tới triệu chứng.
- Logs hoặc traces cho thấy code path mới, dependency mới hoặc giá trị cấu hình bất thường.
- Khi pause rollout hoặc đảo ngược thay đổi, triệu chứng giảm theo cách dự đoán.

### Các tín hiệu làm yếu giả thuyết

- Lỗi đã bắt đầu trước thời điểm thay đổi.
- Workload cũ và mới có tỷ lệ lỗi tương đương.
- Một region chưa deploy cũng gặp cùng sự cố.
- Dependency bên ngoài có incident cùng thời điểm.
- Traffic mix hoặc lượng request thay đổi đáng kể.
- Có một thay đổi khác phù hợp hơn với triệu chứng.

### Bảng so sánh cohort

| Nhóm | Version | Config revision | Error ratio | Latency p95 |
|---|---|---|---:|---:|
| Pod cohort A | v2.18.0 | cfg-318 | 4.8% | 820 ms |
| Pod cohort B | v2.17.4 | cfg-317 | 0.3% | 240 ms |
| Region B | v2.17.4 | cfg-317 | 0.2% | 230 ms |

Nếu số liệu được thu thập trong cùng cửa sổ, cùng định nghĩa SLI và traffic đủ lớn, chênh lệch này hỗ trợ giả thuyết thay đổi có liên quan. Tuy nhiên, vẫn cần loại trừ khác biệt về traffic, dependency và cấu hình hạ tầng giữa các cohort.

## 8. Phân tích từng loại thay đổi

### Application deployment

Kiểm tra:

- Commit SHA, image digest và release version thực tế đang chạy.
- Tỷ lệ rollout theo region, cluster và replica.
- Thay đổi dependency, thư viện, runtime hoặc feature compatibility.
- Startup, readiness, liveness và crash/restart sau deploy.
- Error type, stack trace đã được lọc và trace path trên version mới.
- Khác biệt giữa canary và stable cohort.

Đừng chỉ dựa vào tag như latest hoặc tên release có thể bị ghi đè. Image digest và commit SHA giúp xác định artifact thực tế.

### Configuration change

Kiểm tra:

- Config revision và thời điểm thay đổi được áp dụng.
- Giá trị trước/sau của trường không nhạy cảm.
- Service nào, region nào hoặc workload nào đã nhận cấu hình.
- Cấu hình được reload động hay chỉ đọc lúc process khởi động.
- Có pod nào vẫn dùng revision cũ không.
- Thay đổi có tác động tới timeout, retry, pool size, concurrency, cache hoặc routing không.

Một config update thành công ở control plane chưa chắc process đã reload. Hãy xác minh effective config hoặc revision được workload báo cáo, không chỉ desired state.

### Feature flag

Kiểm tra:

- Flag revision và trạng thái trước/sau.
- Targeting rule, percentage rollout và cohort.
- Có khác biệt giữa người dùng mới/cũ, region hoặc tenant tier không.
- Sự cố có chỉ xảy ra ở request đi qua code path mới không.
- Tắt flag có thực sự vô hiệu hóa code path hay cần restart/reload.

Feature flag có thể thay đổi hành vi mà không tạo deployment. Vì vậy, chỉ xem CI/CD sẽ bỏ lỡ một nguồn change quan trọng.

### Database và data migration

Kiểm tra:

- Migration ID, phase và thời gian chạy.
- Lock wait, long transaction, replication lag và connection pool.
- Query plan trước/sau index hoặc schema change.
- Backfill load và tác động lên I/O.
- Khả năng tương thích giữa code version cũ và schema mới.
- Tác động của rollback schema; một số migration không thể đảo ngược an toàn.

Không rollback ứng dụng một cách máy móc nếu schema đã thay đổi và code cũ không còn tương thích. Cần xác định thứ tự an toàn giữa code rollback, forward fix và migration.

### Infrastructure và dependency

Kiểm tra node replacement, autoscaling, network policy, DNS, load balancer, firewall, certificate, IAM policy và provider status. Một thay đổi hạ tầng có thể ảnh hưởng nhiều service cùng lúc; khi đó correlation theo dependency và failure domain có thể hữu ích hơn việc chỉ tìm deploy của một service.

## 9. Dùng Prometheus và dashboard để đặt change context cạnh alert

Prometheus chủ yếu lưu time series. Change event có thể được thể hiện bằng annotation của dashboard, event store hoặc một metric thông tin có cardinality thấp. Không nên biến mọi change ID, commit SHA hoặc request ID thành nhãn trên các metric số liệu có tần suất cao.

### Dashboard annotations

Một dashboard có thể hiển thị mốc deploy, config revision hoặc feature flag change trên cùng biểu đồ error ratio và latency. Người trực nhìn thấy mối quan hệ thời gian mà không cần trộn change event vào phép tính SLI.

Nội dung annotation nên gồm:

- Service và environment.
- Change type.
- Version hoặc revision ngắn.
- Region/cluster hoặc rollout scope.
- Trạng thái và link tới nguồn gốc.

Không hiển thị secret hoặc giá trị cấu hình nhạy cảm.

### Metric thông tin có cardinality thấp

Nếu cần expose metadata vào Prometheus, có thể dùng một info metric theo service, environment và revision hiện tại, miễn là số series được kiểm soát và revision không tạo lịch sử vô hạn.

Ví dụ minh họa:

~~~text
service_build_info{service="checkout",env="production",version="2.18.0"} 1
~~~

Metric này mô tả version hiện tại, không phải một change log đầy đủ. Khi version đổi, label set mới được tạo; lịch sử có thể được truy vấn trong retention nhưng không nên dùng mỗi commit SHA làm label trên hàng loạt metric request. Change event chi tiết vẫn nên nằm trong event store hoặc CI/CD metadata.

### Quan sát thay đổi của gauge

Hàm changes() có thể đếm số lần giá trị của một gauge thay đổi trong cửa sổ:

~~~promql
changes(kube_deployment_status_observed_generation[1h])
~~~

Đây chỉ là tín hiệu gợi ý rằng generation quan sát được đã đổi trong khoảng một giờ. Nó không cho biết chính xác ai thay đổi, commit nào, nội dung diff ra sao hoặc thời điểm rollout hoàn tất. Scrape có thể bỏ lỡ trạng thái trung gian. Dùng CI/CD, GitOps hoặc audit log làm nguồn change event chính.

### So sánh cohort theo version

Nếu metric đã có nhãn version với cardinality được kiểm soát, có thể so sánh error rate theo version:

~~~promql
sum by (version) (
  rate(http_requests_total{service="checkout",status=~"5.."}[5m])
)
/
sum by (version) (
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Truy vấn này chỉ hữu ích nếu labels version được gắn nhất quán vào request metrics và số version đồng thời được kiểm soát. Nếu version không có trong metric, hãy dùng telemetry đã được phân vùng hợp lý hoặc truy vấn log/trace theo deployment metadata. Không thêm các nhãn có cardinality cao chỉ để tạo một biểu đồ tạm thời.

## 10. Đánh giá blast radius và trạng thái rollout

Khi thay đổi có liên quan, cần biết nó đã chạm tới đâu:

- Bao nhiêu phần trăm replica đã nhận version hoặc config mới?
- Những region/cluster nào đã rollout?
- Có cohort nào chưa nhận thay đổi để làm đối chứng không?
- Những dependency hoặc service nào cùng sử dụng cấu hình đó?
- Có tenant hoặc nhóm người dùng nào được feature flag nhắm tới?
- Có migration nào đã thay đổi schema dùng chung?

Blast radius giúp chọn hành động. Nếu lỗi chỉ xuất hiện trên 10% canary, pause rollout có thể đủ để ngăn mở rộng tác động. Nếu mọi region đã nhận thay đổi và SLO đang bị đe dọa, cần cân nhắc rollback hoặc mitigation nhanh hơn.

### Rollout state cần được diễn giải đúng

| Trạng thái | Ý nghĩa khi triage |
|---|---|
| Pending | Thay đổi chưa bắt đầu hoặc đang chờ điều kiện. |
| Progressing | Đang cập nhật một phần workload; có thể tồn tại nhiều version cùng lúc. |
| Paused | Rollout đã tạm dừng; kiểm tra phần workload đã cập nhật và phần còn lại. |
| Completed | Controller báo rollout hoàn tất; vẫn cần xác minh runtime và health. |
| Failed | Điều kiện rollout thất bại; kiểm tra nguyên nhân và workload hiện tại. |
| Rolled back | Đã yêu cầu hoặc hoàn tất rollback; xác minh mọi replica thực sự quay về version mong muốn. |

Không coi trạng thái Completed là bằng chứng dịch vụ khỏe. Health check có thể không bao phủ mọi luồng nghiệp vụ; hãy tiếp tục theo dõi SLI, synthetic và business outcome.

## 11. Quy trình triage khi alert xuất hiện sau thay đổi

1. **Xác định alert:** ghi alertname, service, severity, thời điểm bắt đầu và phạm vi labels.
2. **Xác định baseline:** so sánh error ratio, latency, saturation và business outcome trước khi alert firing.
3. **Lấy change timeline:** tìm deployment, config, feature flag, infrastructure, dependency và migration trong cửa sổ liên quan.
4. **Xác minh trạng thái thực tế:** version, config revision, rollout state và cohort đang chạy.
5. **So sánh phạm vi:** region/cluster đã nhận thay đổi với nơi chưa nhận; version mới với version cũ.
6. **Đọc tín hiệu chi tiết:** logs, traces, dependency metrics và audit events đã được lọc dữ liệu nhạy cảm.
7. **Lập giả thuyết:** ghi rõ bằng chứng ủng hộ, bằng chứng phản bác và điều chưa biết.
8. **Chọn hành động an toàn:** pause rollout, giảm percentage, disable flag, rollback hoặc giảm tải theo runbook.
9. **Theo dõi sau hành động:** xác minh SLI, error budget, traffic và queue trở về mức chấp nhận được.
10. **Ghi lại timeline:** change ID, alert ID, quyết định, người thực hiện, kết quả và thời điểm.

### Mẫu ghi nhận giả thuyết

~~~text
Giả thuyết:
Deployment checkout v2.18.0 có thể gây tăng lỗi thanh toán.

Bằng chứng ủng hộ:
- Error ratio tăng sau khi rollout bắt đầu.
- Pod v2.18.0 có tỷ lệ timeout cao hơn pod v2.17.4.
- Region chưa rollout vẫn gần baseline.

Bằng chứng phản bác/chưa rõ:
- Payment provider có một đợt tăng latency cùng thời điểm.
- Config revision cfg-318 cũng thay đổi timeout.

Kiểm tra tiếp:
- So sánh trace theo version và dependency.
- Xác minh effective config trên từng pod.
- Đối chiếu provider status và audit log.

Hành động tạm thời:
- Pause rollout tại 25%.
- Chưa rollback database schema vì chưa xác định tương thích.
~~~

Ghi cả bằng chứng phản bác giúp tránh tunnel vision, tức chỉ tìm dữ liệu ủng hộ giả thuyết đầu tiên.

## 12. Quyết định pause, rollback hay tiếp tục điều tra

Không phải mọi thay đổi gần alert đều cần rollback. Quyết định cần xét mức độ tác động, độ chắc chắn của giả thuyết, blast radius và khả năng đảo ngược.

| Tình huống | Hành động có thể cân nhắc | Điều kiện |
|---|---|---|
| Error rate tăng mạnh trên cohort mới, rollout còn tiếp diễn | Pause rollout hoặc giảm percentage. | Có thể ngăn mở rộng tác động nhanh và an toàn. |
| Feature flag mới liên quan trực tiếp tới lỗi | Disable hoặc giảm audience của flag. | Flag có cơ chế tắt an toàn và không tạo trạng thái dữ liệu không nhất quán. |
| Config revision gây timeout/pool bất thường | Revert config hoặc áp dụng giá trị đã biết tốt. | Xác minh giá trị cũ còn tương thích và thay đổi có thể reload. |
| Application release có lỗi rõ, rollback tương thích schema | Rollback về artifact đã biết tốt. | Kiểm tra migration, dữ liệu và side effect trước khi rollback. |
| Migration đang giữ lock và làm latency tăng | Pause/stop theo runbook migration hoặc áp dụng mitigation chuyên biệt. | Không hủy transaction hoặc migration nếu có nguy cơ làm hỏng dữ liệu. |
| Dependency bên ngoài suy giảm, deploy không liên quan | Giữ rollout nếu an toàn, xử lý dependency và giảm tác động. | Có bằng chứng lỗi nằm ngoài service change. |
| Bằng chứng mâu thuẫn, blast radius chưa rõ | Pause thay đổi rủi ro cao và tiếp tục thu thập dữ liệu. | Không thực hiện hành động khó đảo ngược khi chưa hiểu trạng thái. |

### Kiểm tra an toàn trước rollback

- Có artifact hoặc revision trước đó đã biết tốt không?
- Schema và dữ liệu hiện tại có tương thích với code cũ không?
- Config cũ còn hợp lệ với dependency hiện tại không?
- Có side effect không thể đảo ngược như gửi thanh toán, gửi email hoặc ghi dữ liệu không?
- Rollback có làm mất dữ liệu hoặc gây thêm downtime không?
- Có thể giảm blast radius bằng pause, canary hoặc feature flag trước không?
- Ai có quyền phê duyệt và thực hiện hành động?

Với thay đổi dữ liệu, migration và security policy, rollback có thể nguy hiểm hơn forward fix. Luôn theo runbook và quyền phê duyệt của hệ thống.

## 13. Thiết kế cảnh báo có change context

Alert nên cung cấp link tới timeline hoặc dashboard thay đổi, không nhồi toàn bộ lịch sử deploy vào annotation.

Ví dụ cấu trúc notification:

~~~yaml
labels:
  service: checkout
  team: checkout
  env: production
  severity: page
annotations:
  summary: "Checkout error ratio tăng cao"
  description: "Error ratio vượt ngưỡng tại cluster {{ $labels.cluster }}."
  dashboard_url: "https://grafana.example.internal/d/checkout-health"
  change_timeline_url: "https://changes.example.internal/services/checkout"
  runbook_url: "https://runbooks.example.internal/checkout/high-error-ratio"
~~~

URL ở đây là ví dụ. Trong triển khai thật, các link phải được kiểm soát truy cập, không chứa credential hoặc dữ liệu cá nhân và có bộ lọc service/environment phù hợp.

Change context nên hiển thị:

- Thay đổi gần nhất và trạng thái thực tế.
- Version/config trước và sau.
- Phạm vi rollout.
- Actor hoặc automation identity theo quyền truy cập.
- Liên kết tới pipeline, diff hoặc audit event.
- Cảnh báo rõ khi dữ liệu thay đổi chưa đầy đủ hoặc ingest bị trễ.

Không tự động gắn nhãn “caused by deploy” chỉ vì timestamp gần nhau. Dùng mô tả trung tính như “change observed before alert” hoặc “change candidate” cho tới khi có bằng chứng mạnh hơn.

## 14. Kiểm thử chất lượng change context

Một change timeline cần được kiểm tra như một phần của hệ thống observability.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Deploy hoàn tất bình thường | Timeline ghi version, artifact, scope và trạng thái completed. |
| Rollout chỉ thành công một phần | Hiển thị phần workload đã nhận và phần còn lại. |
| GitOps desired revision khác runtime | Dashboard chỉ ra drift và nguồn trạng thái. |
| Config update không được process reload | Event applied không bị nhầm thành effective config. |
| Feature flag đổi targeting | Timeline ghi revision và phạm vi audience, không chứa dữ liệu cá nhân. |
| Audit event đến trễ | Giữ event time và ingest time để sắp xếp đúng. |
| Hai change cùng thời điểm | Hiển thị riêng từng change ID và provenance. |
| Không có change event | Triage ghi rõ “không tìm thấy event trong nguồn đã kiểm tra”, không kết luận không có thay đổi. |
| Secret xuất hiện trong config diff | Bộ lọc loại bỏ giá trị nhạy cảm trước khi lưu hoặc hiển thị. |
| Rollback được yêu cầu nhưng chưa hoàn tất | Timeline phân biệt requested, started và observed rollback. |

### Đo độ đầy đủ của change data

Theo dõi:

- Tỷ lệ deployment có change event và source_ref hợp lệ.
- Độ trễ từ event time tới ingest time.
- Tỷ lệ change có đủ service, environment và scope.
- Tỷ lệ event có trạng thái runtime observed.
- Số lần config drift giữa desired và effective state.
- Số change không thể đối chiếu với alert do thiếu metadata.
- Tỷ lệ link tới nguồn gốc còn truy cập được.

Không có change event không chứng minh hệ thống không thay đổi. Có thể một thao tác thủ công hoặc thay đổi ngoài băng chưa được ingest. Theo dõi coverage của nguồn dữ liệu là một phần của độ tin cậy change context.

## 15. Checklist khi triage và trước khi triển khai

- [ ] Alert có thời điểm bắt đầu, service, environment và phạm vi rõ ràng.
- [ ] Timeline bao gồm deployment, config, feature flag, infrastructure, dependency và migration phù hợp.
- [ ] Event có change ID, event time, ingest time, source và trạng thái.
- [ ] Đã xác minh version và config thực tế trên workload.
- [ ] Đã kiểm tra rollout một phần, drift và cohort chưa nhận thay đổi.
- [ ] Đã so sánh SLI/SLI component trước và sau change.
- [ ] Đã kiểm tra logs, traces, dependency và business outcome.
- [ ] Giả thuyết có cả bằng chứng ủng hộ và phản bác.
- [ ] Không kết luận nhân quả chỉ dựa trên timestamp.
- [ ] Blast radius và khả năng đảo ngược đã được đánh giá.
- [ ] Pause/rollback/feature flag action tuân theo runbook và quyền phê duyệt.
- [ ] Change metadata không chứa secret hoặc dữ liệu cá nhân không cần thiết.
- [ ] Notification dẫn tới change timeline và runbook có quyền truy cập phù hợp.
- [ ] Có theo dõi freshness, completeness và provenance của change events.
- [ ] Incident timeline ghi lại quyết định, actor, change ID và kết quả.

## Kết luận

Đưa deployment và configuration changes vào bối cảnh giúp người trực rút ngắn thời gian điều tra và xác định đúng phạm vi có thể bị ảnh hưởng. Hãy thu thập thay đổi từ CI/CD, GitOps, runtime, audit log, feature flag và migration; chuẩn hóa thành timeline có provenance và trạng thái thực tế; rồi so sánh cohort trước/sau để kiểm tra giả thuyết. Thời điểm gần nhau chỉ là manh mối. Quyết định pause, rollback hoặc tiếp tục điều tra cần dựa trên SLI, blast radius, bằng chứng kỹ thuật và khả năng đảo ngược an toàn.
