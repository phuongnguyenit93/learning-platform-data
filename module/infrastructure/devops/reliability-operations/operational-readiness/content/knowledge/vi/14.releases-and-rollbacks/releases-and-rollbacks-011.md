# Ghi nhận phiên bản đang phục vụ và người chịu trách nhiệm theo dõi

Khi một release được triển khai, câu hỏi “production đang chạy phiên bản nào?” nghe có vẻ đơn giản nhưng câu trả lời thường không phải một chuỗi version duy nhất. Rolling deployment có thể đang phục vụ đồng thời hai phiên bản. Canary chỉ nhận một phần traffic. Một worker có thể chạy image mới trong khi API vẫn chạy image cũ. Một vùng đã hoàn tất rollout nhưng vùng khác chưa bắt đầu. Một số instance đã được cập nhật nhưng chưa sẵn sàng nhận traffic.

Khi xảy ra sự cố, nhóm cần biết phiên bản nào thực sự đang phục vụ request, artifact đó được tạo từ commit nào, cấu hình và schema nào đang đi cùng, ai đang theo dõi rollout và ai có quyền quyết định dừng hoặc quay lui. Nếu thông tin này không rõ, việc điều tra dễ dựa trên giả định, cảnh báo có thể không tới đúng người và một release có thể bị bỏ mặc sau khi pipeline kết thúc.

Ghi nhận phiên bản đang phục vụ là việc duy trì một bản mô tả có thể kiểm chứng về trạng thái runtime thực tế. Gắn người chịu trách nhiệm theo dõi giúp bảo đảm có người quan sát SLI, nhận cảnh báo, xử lý sai lệch và bàn giao rõ ràng khi kết thúc thời gian theo dõi release.

## 1. Phân biệt phiên bản được tạo, được triển khai và đang phục vụ

Ba trạng thái này không đồng nghĩa:

- **Built:** artifact đã được tạo từ một lần build. Nó có thể đang nằm trong registry nhưng chưa được triển khai.
- **Deployed:** artifact đã được đưa tới một môi trường hoặc workload. Một deployment có thể chưa sẵn sàng hoặc chưa nhận traffic.
- **Serving:** instance hoặc workload đang thực sự xử lý request, message hoặc công việc production.

Một release có thể được deploy thành công nhưng chưa serving vì readiness check thất bại. Một instance cũ có thể vẫn serving trong lúc instance mới đang khởi động. Một canary có thể serving 5% traffic dù phần lớn traffic vẫn vào version trước.

Vì vậy, release record cần phân biệt ý định triển khai với trạng thái thực tế. Pipeline manifest mô tả artifact được yêu cầu; runtime inventory, orchestrator hoặc telemetry cho biết artifact nào đang chạy và có nhận traffic hay không.

| Trạng thái | Bằng chứng cần có | Cách diễn giải |
|---|---|---|
| Built | Build ID, source commit, artifact digest, build result | Có thể phát hành, chưa chứng minh đã deploy |
| Deployed | Deployment ID, environment, desired artifact, rollout status | Đã được áp dụng hoặc đang được áp dụng |
| Ready | Instance health/readiness và dependency checks | Có khả năng nhận traffic theo readiness policy |
| Serving | Traffic hoặc workload thực tế gắn với instance/version | Đang xử lý hoạt động production |
| Draining | Instance ngừng nhận việc mới nhưng còn hoàn tất việc đang chạy | Chưa nên tính là serving bình thường, vẫn cần theo dõi cho tới khi drain xong |
| Retired | Không còn traffic/workload và đã rời khỏi runtime inventory | Có thể đưa ra khỏi danh sách phiên bản đang phục vụ sau khi xác minh |

Không nên đánh dấu một release là hoàn tất chỉ vì pipeline trả về success. Cần xác nhận phiên bản đang serving ở từng vùng, cluster, workload hoặc nhóm traffic liên quan.

## 2. Xác định một phiên bản bằng danh tính có thể truy vết

Một chuỗi như 2.4.1 hữu ích cho con người nhưng có thể không đủ để nhận diện chính xác artifact. Hai build có thể cùng version nếu pipeline cho phép build lại; tag container cũng có thể bị ghi đè nếu registry không áp dụng immutable tag.

Release record nên kết hợp các trường:

| Trường | Mục đích |
|---|---|
| Service name | Xác định dịch vụ hoặc thành phần |
| Application version | Version sản phẩm, ví dụ 2.4.1 |
| Artifact digest | Định danh bất biến của image/package được triển khai |
| Source commit | Commit hoặc revision nguồn tạo ra artifact |
| Build ID | Lần chạy pipeline tạo artifact |
| Release ID | Định danh đợt phát hành hoặc change record |
| Environment | Production, staging hoặc môi trường tương ứng |
| Region/cluster/namespace | Xác định phạm vi triển khai |
| Workload/role | API, worker, scheduler, consumer hoặc thành phần cụ thể |
| Config revision | Revision cấu hình đã áp dụng, không chứa secret |
| Schema version | Phiên bản migration hoặc schema liên quan |
| Runtime/platform | Runtime, base image hoặc nền tảng có ảnh hưởng |
| Deployed at | Thời điểm bắt đầu áp dụng |
| Serving since | Thời điểm xác nhận bắt đầu nhận traffic hoặc workload |
| Rollout state | Pending, progressing, canary, completed, paused, rolled back |
| Owner/on-call | Nhóm và người/ca trực chịu trách nhiệm theo dõi |

Với container, nên ghi cả image reference và digest. Tag giúp đọc nhanh; digest giúp xác định đúng nội dung artifact. Với package hoặc VM image, dùng checksum, package version hoặc image ID tương ứng.

Không đưa secret, token, password hoặc giá trị cấu hình nhạy cảm vào release record. Chỉ ghi config revision, secret reference/version nếu được phép và metadata không tiết lộ nội dung.

## 3. Nguồn sự thật cho phiên bản đang phục vụ

Không có một nguồn duy nhất phù hợp cho mọi nền tảng. Cần quy định nguồn nào trả lời câu hỏi nào:

- **CI/CD release manifest:** artifact nào đã được phê duyệt và pipeline dự kiến triển khai.
- **Deployment controller/orchestrator:** desired state, rollout status, replica và revision đã áp dụng.
- **Runtime inventory:** container, process, package hoặc workload thực tế đang chạy.
- **Traffic telemetry:** version nào thực sự nhận request hoặc message.
- **Artifact registry:** digest, metadata, chữ ký và nguồn gốc của artifact.
- **Change/release record:** ai phê duyệt, thời gian, phạm vi và lý do thay đổi.

Một manifest trong Git không đủ chứng minh mọi instance đã chạy đúng version. Một dashboard chỉ hiển thị version từ label do ứng dụng tự khai báo cũng có thể sai nếu label không được cập nhật cùng binary.

Nên đối chiếu ít nhất hai lớp bằng chứng:

1. Desired deployment state: hệ thống định triển khai artifact nào.
2. Actual runtime state: instance đang chạy digest/version nào.
3. Serving evidence: traffic hoặc workload có đi qua instance đó không.

Nếu các nguồn không khớp, ghi nhận trạng thái unknown hoặc drift để điều tra. Không tự chọn nguồn thuận tiện nhất rồi coi toàn bộ môi trường đã đồng nhất.

## 4. Ghi nhận phiên bản theo từng phạm vi triển khai

Một dịch vụ production có thể gồm nhiều workload:

- API deployment.
- Background worker.
- Scheduler hoặc cron job.
- Message consumer.
- Migration job.
- Admin hoặc internal tool.
- Sidecar, agent hoặc adapter tích hợp.

Không nên chỉ ghi một version ở cấp service nếu các thành phần có vòng đời phát hành riêng. Release inventory cần thể hiện thành phần nào đang chạy version nào.

Tùy kiến trúc, phạm vi ghi nhận có thể gồm:

- Environment và region.
- Cluster, namespace hoặc node pool.
- Deployment, StatefulSet, VM group hoặc task group.
- Replica/instance identity.
- Workload role và traffic class.
- Tenant hoặc ring nếu rollout phân theo nhóm.

Với hệ thống nhiều vùng, hãy phân biệt rollout hoàn tất ở một region với rollout hoàn tất toàn cầu. Với canary, cần ghi tỷ lệ traffic hoặc nhóm người dùng được đưa vào version mới. Với worker, cần ghi consumer group và số worker đang chạy từng version.

Một bản ghi cấp service nên có thể tổng hợp thành bảng chi tiết theo workload và vùng. Nếu chỉ ghi “production = 2.4.1” trong khi một worker quan trọng vẫn chạy 2.3.8, người trực sẽ không có đủ thông tin để giải thích lỗi hoặc quyết định rollback.

## 5. Release manifest và bản ghi triển khai

Release manifest là tài liệu có cấu trúc mô tả nội dung và phạm vi của một release. Nó giúp kết nối artifact, môi trường, cấu hình, schema, owner và kế hoạch theo dõi.

Ví dụ minh họa:

~~~yaml
release:
  id: rel-2026-12-01-042
  service: order-api
  application_version: 2.4.1
  source_commit: 8f31a2c
  build_id: pipeline-18452
  artifact:
    image: registry.example.internal/order-api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  target:
    environment: production
    regions:
      - ap-southeast-1
    workloads:
      - order-api
      - order-worker
  compatibility:
    schema_version: 0187
    config_revision: order-prod-r42
  rollout:
    strategy: canary
    initial_traffic_percent: 5
    observation_window_minutes: 30
  ownership:
    service_team: commerce-platform
    release_owner: oncall-commerce
    observer: primary-release-observer
    escalation: commerce-oncall
~~~

Các giá trị chỉ minh họa cấu trúc. Khi triển khai thực tế, không dùng tên người hoặc nhóm giả định; lấy owner và tuyến trực từ service profile hoặc hệ thống quản lý ca trực đã được tổ chức xác nhận.

Manifest không nên bị sửa đè sau mỗi lần deploy. Nên lưu release ID và lịch sử sự kiện để truy vết:

- Ai yêu cầu và phê duyệt release.
- Artifact nào được chọn.
- Khi nào rollout bắt đầu và kết thúc.
- Từng region/workload chuyển trạng thái lúc nào.
- Ai xác nhận bắt đầu observation window.
- Alert hoặc guardrail nào đã kích hoạt.
- Có pause, retry, rollback hay roll-forward không.
- Ai kết thúc theo dõi và nhận bàn giao.

## 6. Phân biệt Service Owner, Release Owner và Release Observer

Một dịch vụ có thể có nhiều vai trò liên quan tới phát hành. Cần phân biệt trách nhiệm để không xảy ra tình trạng ai cũng nghĩ người khác đang theo dõi.

| Vai trò | Trách nhiệm chính |
|---|---|
| Service Owner | Chịu trách nhiệm dài hạn về dịch vụ, chất lượng, rủi ro và vận hành |
| Release Owner | Điều phối release, kiểm tra điều kiện bắt đầu, quyết định tiến độ và phối hợp các nhóm |
| Release Observer | Theo dõi SLI, dashboard, alert và hành vi phiên bản trong observation window |
| On-call Responder | Nhận và xử lý cảnh báo theo lịch trực, điều tra sự cố và kích hoạt runbook |
| Change Approver | Phê duyệt thay đổi theo quyền hạn và quy trình change management |
| Dependency Owner | Hỗ trợ khi sự cố hoặc thay đổi liên quan tới dependency thuộc nhóm mình |
| Incident Commander | Điều phối xử lý khi sự kiện được xác định là incident cần chỉ huy tập trung |

Trong nhóm nhỏ, một người có thể đảm nhiệm nhiều vai trò, nhưng bản ghi phải nêu rõ vai trò nào đang được người đó thực hiện. Release Owner không tự động đồng nghĩa với người trực 24/7 sau khi release kết thúc.

### Người theo dõi phải được chỉ định cụ thể

Bản ghi ownership nên có:

- Team/service owner.
- Primary observer hoặc release owner trong thời gian theo dõi.
- Backup observer nếu người chính vắng mặt.
- On-call rotation hoặc escalation route sau observation window.
- Thời điểm bắt đầu và kết thúc trách nhiệm.
- Kênh nhận cảnh báo và cách liên hệ.
- Người có quyền pause, rollback hoặc yêu cầu hỗ trợ.

Nếu chỉ ghi tên một cá nhân mà không có backup hoặc tuyến trực sau giờ làm việc, release có thể không được theo dõi khi người đó vắng mặt. Nếu chỉ ghi tên một team chung chung mà không có rotation hoặc queue nhận cảnh báo, trách nhiệm cũng có thể bị bỏ trống.

## 7. Xác định thời gian theo dõi sau phát hành

Observation window là khoảng thời gian mà release được theo dõi có chủ đích sau khi bắt đầu nhận traffic hoặc workload production. Thời gian cần dựa trên đặc tính dịch vụ và rủi ro của thay đổi.

Các yếu tố cần xem:

- Tốc độ xuất hiện traffic và đủ mẫu để đánh giá.
- Chu kỳ nghiệp vụ, ví dụ batch theo giờ hoặc settlement cuối ngày.
- Tần suất job nền và consumer message.
- Độ trễ của dữ liệu hoặc kết quả downstream.
- Peak hour, traffic burst hoặc thời điểm có tải đặc biệt.
- Tính nghiêm trọng của thay đổi schema, dependency hoặc security.
- Thời gian cần để phát hiện lỗi hiếm hoặc trạng thái tích lũy.

Một release thay đổi giao diện ít rủi ro có thể cần observation ngắn hơn một release thay đổi payment, migration hoặc queue processing. Tuy nhiên, thời gian không nên chỉ được đặt theo cảm tính. Cần xác định điều kiện kết thúc dựa trên số lượng mẫu, business cycle và guardrail.

### Observation window cần có tiêu chí hoàn tất

Không kết thúc theo dõi chỉ vì đã hết 30 phút. Hãy kiểm tra:

- Đã có đủ traffic hoặc workload đại diện chưa?
- Error rate, latency và saturation có ổn định không?
- Business metric quan trọng có đạt không?
- Background job, queue và downstream đã xử lý hết backlog liên quan chưa?
- Có alert đang mở hoặc lỗi chưa được giải thích không?
- Các region và workload đã đạt trạng thái mong đợi chưa?
- Các action item còn lại đã có owner và hạn xử lý chưa?

Nếu traffic quá thấp để đánh giá, observation window cần được kéo dài hoặc bổ sung synthetic test và bằng chứng khác. Không nên tuyên bố release ổn định chỉ từ một khoảng thời gian không có request.

## 8. Theo dõi SLI và business metric theo phiên bản

Khi có nhiều version cùng phục vụ, metric cấp service có thể che khuất regression chỉ xảy ra ở version mới. Nên phân đoạn số đo theo release/version trong phạm vi cardinality cho phép.

Các tín hiệu nên theo dõi:

- Request rate, success rate và error rate theo version.
- p50, p95, p99 latency theo route hoặc nhóm thao tác.
- Timeout, retry và dependency failure.
- CPU, memory, throttling, connection pool và queue saturation.
- Readiness, restart, crash loop và số instance serving.
- Consumer lag, dead-letter và job completion.
- Business metric như order completion, payment success, login success hoặc data freshness.
- Config/schema mismatch và unsupported event version.

So sánh version mới với baseline hoặc version trước trong cùng điều kiện. Cần phân biệt lỗi do release với thay đổi traffic mix, region, dependency hoặc chiến dịch nghiệp vụ.

### Label metric có kiểm soát

Có thể dùng các label ổn định như service, environment, region, version và release ID nếu số lượng giá trị được kiểm soát. Không đưa user ID, request ID, raw commit message hoặc dữ liệu tự do có cardinality cao vào metric label.

Instance ID, pod name hoặc trace ID thường phù hợp hơn trong log/trace hoặc inventory chi tiết. Với metric tổng hợp, nên giới hạn chiều phân đoạn để tránh tăng chi phí và làm hệ thống monitoring quá tải.

### Đối chiếu serving version

Dashboard nên cho biết:

- Desired version theo deployment controller.
- Actual version/digest theo runtime inventory.
- Số instance ready và serving theo version.
- Traffic share theo version hoặc ring.
- Instance còn chạy version cũ.
- Instance đã deploy nhưng chưa ready.
- Workload đang drain hoặc chưa cập nhật.

Nếu desired state là 2.4.1 nhưng runtime vẫn có instance 2.3.8, cần biết instance đó còn nhận traffic không và có nằm trong cửa sổ rollout cho phép hay không.

## 9. Theo dõi tiến trình rollout và version skew

Version skew là tình trạng nhiều phiên bản cùng tồn tại. Nó có thể được chấp nhận trong một khoảng thời gian, nhưng cần có giới hạn.

Release plan nên quy định:

- Những cặp version nào được phép cùng tồn tại.
- Tối đa bao nhiêu instance hoặc traffic còn ở version cũ.
- Thời gian tối đa để hoàn thành rollout.
- Consumer/worker nào cần nâng cấp trước producer.
- Khi nào phiên bản cũ phải được drain.
- Điều kiện dừng rollout nếu version skew kéo dài.

Không phải mọi workload phải có cùng version tuyệt đối. Một API và worker có thể phát hành độc lập nếu contract tương thích. Điều quan trọng là biết tổ hợp nào được hỗ trợ và tổ hợp nào cần xử lý.

Một báo cáo version skew có thể gồm:

| Workload | Version đang serving | Tỷ lệ/instance | Trạng thái | Hành động |
|---|---|---:|---|---|
| API | 2.4.1 | 90% traffic | Canary/expanding | Tiếp tục quan sát |
| API | 2.3.8 | 10% traffic | Previous version | Drain theo rollout plan |
| Worker | 2.3.8 | 4 worker | Chưa nâng cấp | Chờ xác nhận consumer compatibility |
| Scheduler | 2.4.1 | 1 instance | Ready | Theo dõi job tiếp theo |

Đây là ví dụ minh họa. Tỷ lệ thực tế phải lấy từ deployment và telemetry. Không suy ra traffic share từ số replica nếu load balancer phân phối không đều.

## 10. Phân công trách nhiệm theo từng giai đoạn release

Ownership cần được gắn với mốc thời gian và trạng thái cụ thể.

### Trước khi rollout

Release Owner xác nhận:

- Release manifest và artifact digest.
- Service Owner, observer, backup observer và on-call route.
- Compatibility matrix và dependency readiness.
- Dashboard, alert, runbook và synthetic check.
- Observation window và exit criteria.
- Người có quyền pause/rollback hoặc chuyển sang roll-forward.

### Trong rollout

Release Observer theo dõi:

- Serving version và traffic share.
- SLI/SLO, business metric và dependency health.
- Error log, trace và version-specific alert.
- Version skew và workload chưa ready.
- Tác động theo region, tenant hoặc ring.

Release Owner điều phối quyết định:

- Tiếp tục mở rộng rollout.
- Pause để điều tra.
- Rollback nếu phiên bản cũ còn tương thích.
- Roll forward nếu rollback không an toàn.
- Kích hoạt incident process nếu tác động vượt phạm vi release.

### Sau rollout

Observer xác nhận exit criteria và ghi kết quả. Service Owner hoặc on-call rotation tiếp nhận các cảnh báo tồn tại sau observation window. Các action item cần có owner, due date và mức độ ưu tiên.

Không kết thúc ownership bằng một dòng “deploy done”. Cần có xác nhận bàn giao để biết ai chịu trách nhiệm từ thời điểm nào.

## 11. RACI mẫu cho theo dõi release

RACI giúp phân biệt người thực hiện (Responsible), người chịu trách nhiệm cuối cùng (Accountable), người cần tham vấn (Consulted) và người cần được thông báo (Informed).

| Hoạt động | Service Owner | Release Owner | Observer | On-call | Change Approver |
|---|---|---|---|---|---|
| Xác định rủi ro và SLI | A | C | C | C | I |
| Chuẩn bị release manifest | C | A/R | I | I | I |
| Xác nhận dashboard và alert | A | C | R | C | I |
| Theo dõi rollout | I | A | R | C | I |
| Pause rollout | C | A/R | R (theo quyền được giao) | C | I |
| Quyết định rollback/roll-forward | A hoặc người được ủy quyền | R | C | C | C |
| Xử lý incident | C | C | R hoặc C | R | I |
| Bàn giao sau observation | A | R | R | R | I |

RACI phải được điều chỉnh theo mô hình tổ chức và quyền thực tế. Không gán quyền rollback cho Observer nếu họ chỉ có nhiệm vụ giám sát và không được ủy quyền thay đổi production.

## 12. Cảnh báo phải đi tới đúng người

Alert cần gắn với service và mức độ tác động. Thông tin version/release giúp người trực xác định phạm vi, nhưng không nên hardcode tên cá nhân vào rule.

Một alert tốt nên bao gồm:

- Service, environment, region và workload.
- Version/release ID liên quan nếu xác định được.
- SLI hoặc tín hiệu vi phạm và thời điểm bắt đầu.
- Phạm vi ảnh hưởng và số instance/traffic bị tác động.
- Dashboard và trace/log liên quan.
- Runbook hoặc bước điều tra đầu tiên.
- Tuyến on-call/escalation được cấu hình qua hệ thống trực.

Alert cần được route tới primary on-call hoặc team rotation. Nếu release đang trong observation window, observer được thêm vào kênh theo dõi hoặc notification theo quy trình. Sau khi kết thúc window, cảnh báo trở lại tuyến vận hành thường trực.

Không nên để cảnh báo chỉ gửi vào một kênh chat không có người nhận trách nhiệm. Cũng không nên gửi mọi cảnh báo tới toàn bộ tổ chức; điều đó làm giảm khả năng phản ứng và gây alert fatigue.

## 13. Ghi nhận release history và audit trail

Release history giúp trả lời ai đã triển khai gì, khi nào, ở đâu và kết quả ra sao. Đây là bằng chứng quan trọng khi điều tra regression hoặc kiểm toán thay đổi.

Một release event nên lưu:

- Release ID và change ticket.
- Service và phạm vi môi trường.
- Artifact version, digest và source commit.
- Người yêu cầu, approver và người thực hiện.
- Thời điểm bắt đầu, từng giai đoạn và kết thúc.
- Deployment controller revision.
- Trạng thái serving theo region/workload.
- Observation result và guardrail.
- Pause, retry, rollback hoặc roll-forward event.
- Người bàn giao và người nhận bàn giao.
- Action item, owner và due date.

Audit trail cần chống sửa đổi ngoài quy trình và có retention phù hợp. Nếu release record được cập nhật trạng thái, nên lưu sự kiện thay đổi thay vì chỉ ghi đè trạng thái cuối.

Release history không nên chứa secret, token hoặc payload production nhạy cảm. Khi cần liên kết tới log hoặc incident, dùng ID và URL nội bộ có kiểm soát quyền truy cập.

## 14. Ví dụ: theo dõi canary cho Order API

Một release Order API 2.4.1 được triển khai ở production. Image digest và commit đã được phê duyệt. Canary nhận 5% traffic trong region đầu tiên; version 2.3.8 vẫn phục vụ phần còn lại.

Trước rollout, Release Owner chỉ định observer trong 45 phút đầu và xác nhận on-call commerce là tuyến escalation sau thời gian đó. Dashboard hiển thị request rate, p95 latency, error rate, payment success, dependency timeout và serving version theo release.

Trong 10 phút đầu, canary có error rate tăng từ 0,2% lên 2,1%, tập trung ở request gọi Payment API. Observer ghi nhận release ID, version, region, trace mẫu và thời điểm bắt đầu. Release Owner pause mở rộng traffic và phối hợp Payment Owner điều tra.

Nếu lỗi được xác định là regression trong code và schema/config vẫn tương thích với version cũ, Release Owner có thể quyết định rollback theo quyền được phê duyệt. Nếu dữ liệu đã được ghi theo format mới mà version cũ không đọc được, nhóm phải đánh giá roll-forward hoặc adapter thay vì rollback mù quáng.

Sau khi xử lý, observer xác minh traffic quay về trạng thái ổn định, payment success phục hồi và không còn instance mới nhận traffic. Release history lưu quyết định, người thực hiện, artifact cuối cùng đang serving và action item. Service Owner nhận bàn giao các việc còn lại.

## 15. Bàn giao trách nhiệm sau observation window

Một release có thể đã ổn định nhưng vẫn còn việc theo dõi như backlog, lỗi hiếm, dependency issue hoặc action item. Bàn giao cần làm rõ:

- Phiên bản cuối cùng đang serving theo từng workload/region.
- Phiên bản cũ còn tồn tại và lý do.
- SLI/business metric trong observation window.
- Alert đã kích hoạt và cách xử lý.
- Incident hoặc change record liên quan.
- Action item chưa đóng, owner và due date.
- Risk/exception còn hiệu lực.
- Runbook hoặc dashboard cần cập nhật.
- Người/team nhận trách nhiệm sau release.
- Thời điểm chuyển giao có hiệu lực.

Người nhận bàn giao cần xác nhận đã tiếp nhận. Nếu không có người nhận hoặc on-call route chưa hoạt động, release chưa hoàn tất về mặt vận hành.

## 16. Xử lý trường hợp không xác định được serving version

Có thể có instance không gửi telemetry, agent bị lỗi, label version sai hoặc runtime inventory chưa cập nhật. Khi đó, trạng thái serving version không đầy đủ.

Hành động nên thực hiện:

1. Xác định phạm vi không quan sát được: instance, region, worker hoặc traffic class.
2. Đối chiếu deployment controller với runtime/container inventory.
3. Kiểm tra image digest hoặc binary metadata trực tiếp từ workload.
4. Kiểm tra traffic/access log để xác định instance có nhận request không.
5. Ghi trạng thái unknown và owner điều tra.
6. Không kết luận rollout hoàn tất cho tới khi phạm vi critical được xác minh hoặc có risk acceptance.

Không nên gán version dựa trên tag mong muốn nếu không xác minh digest thực tế. Nếu version telemetry sai, cần sửa instrumentation và ghi nhận khoảng thời gian dữ liệu không đáng tin cậy.

## 17. Checklist ghi nhận version và ownership trước production

1. Có release ID và manifest gắn với artifact được phê duyệt.
2. Ghi application version, digest/checksum, source commit và build ID.
3. Ghi schema version, config revision và runtime/platform liên quan.
4. Ghi phạm vi environment, region, cluster, workload và tenant/ring nếu có.
5. Phân biệt built, deployed, ready, serving, draining và retired.
6. Có nguồn dữ liệu xác minh desired state, actual runtime state và serving traffic.
7. Dashboard hiển thị số instance và traffic share theo version.
8. Có kiểm soát version skew và thời gian tối đa giữ phiên bản cũ.
9. Metric/trace/log có release/version metadata với cardinality phù hợp.
10. Đã chỉ định Service Owner, Release Owner, primary observer và backup.
11. Có on-call rotation, escalation route và người có quyền pause/rollback.
12. Observation window có thời lượng, mẫu traffic và exit criteria rõ.
13. Alert có service, version/release context, dashboard, runbook và tuyến nhận.
14. Release history lưu approval, deployment event, observation result và quyết định.
15. Bàn giao sau release có người nhận, thời điểm hiệu lực và action item.
16. Trạng thái unknown hoặc thiếu telemetry có owner và không bị coi là rollout hoàn tất.

Ghi nhận phiên bản đang phục vụ giúp nhóm biết chính xác artifact nào đang xử lý công việc production. Gắn từng release với người theo dõi, tuyến on-call và điều kiện bàn giao bảo đảm cảnh báo có người nhận, quyết định rollout có người chịu trách nhiệm và trạng thái vận hành có thể truy vết sau khi phát hành.
