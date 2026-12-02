# Đánh dấu thời điểm triển khai và liên kết với danh tính gói

Khi latency tăng hoặc error rate đột ngột thay đổi, nhóm vận hành cần biết sự kiện nào đã xảy ra gần thời điểm đó. Một lần deploy, thay đổi cấu hình, migration, traffic switch hoặc bật feature flag có thể làm thay đổi hành vi hệ thống. Nếu dashboard không ghi nhận mốc thay đổi và không liên kết được mốc đó với artifact thực tế, người điều tra phải tự tìm trong nhiều pipeline, log và lịch phát hành.

**Deployment marker** là sự kiện đánh dấu một thay đổi triển khai trên dòng thời gian quan sát. Marker cần cho biết thay đổi bắt đầu/kết thúc khi nào, tác động tới service và môi trường nào, dùng artifact/config nào và kết quả ra sao. Khi liên kết marker với digest bất biến của artifact, nhóm có thể so sánh metric trước và sau thay đổi, xác định phiên bản đang chạy và truy vết từ tín hiệu runtime về lần phát hành cụ thể.

## 1. Vì sao cần đánh dấu thời điểm triển khai?

Metric, log và trace thường được xem theo dòng thời gian. Nếu không có sự kiện thay đổi đi kèm, một biểu đồ error rate chỉ cho thấy lỗi tăng lúc nào, nhưng không chỉ ra phiên bản hoặc thao tác nào vừa thay đổi.

Deployment marker giúp:

- Đặt thời điểm bắt đầu và hoàn tất rollout lên dashboard.
- So sánh latency, error rate, throughput và saturation trước/sau release.
- Phân biệt lỗi xuất hiện ngay sau cutover với lỗi đã tồn tại trước đó.
- Xác định service, region, cluster hoặc nhóm instance đã được cập nhật.
- Liên kết metric bất thường với artifact digest, source revision và config revision.
- Đánh giá canary hoặc rollout theo từng giai đoạn.
- Ghi nhận rollback, hotfix, migration và thay đổi cấu hình như những sự kiện riêng.
- Hỗ trợ incident review và đo thời gian từ thay đổi tới khi phát hiện/khắc phục.

Marker cung cấp ngữ cảnh thời gian để điều tra. Nó không tự chứng minh deployment là nguyên nhân của một sự cố; cần kết hợp bằng chứng từ metric, log, trace, thay đổi khác và phạm vi ảnh hưởng thực tế.

## 2. Phân biệt release, deployment và execution

Một release logic có thể được triển khai nhiều lần hoặc tới nhiều môi trường. Một pipeline execution có thể build artifact, kiểm thử hoặc thực hiện một lần deploy. Cần phân biệt các định danh để không gộp nhiều sự kiện khác nhau thành một marker chung.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Release | Một phiên bản được chuẩn bị/phê duyệt để phát hành | `rel-orders-2026-12-02-04` |
| Artifact | Gói nội dung bất biến được build | `orders-api@sha256:...` |
| Deployment | Một lần áp dụng artifact lên target cụ thể | `prod-orders-ap-southeast-1-042` |
| Execution | Một lần chạy pipeline/job/automation | `run-8421` |
| Rollout phase | Một giai đoạn trong deployment | `canary-10-percent`, `full-traffic` |
| Change event | Một thay đổi cụ thể có thể ảnh hưởng runtime | deploy, config update, migration, feature flag |

Ví dụ, release `2.5.0` có thể được deploy lên staging rồi production. Đây là hai deployment khác nhau, dù dùng cùng artifact digest. Nếu production được triển khai ở hai region theo thời điểm khác nhau, mỗi region cần marker riêng hoặc một event cha có các sự kiện con theo target. Không nên dùng một timestamp duy nhất để mô tả toàn bộ quá trình phân tán.

## 3. Liên kết marker với danh tính artifact

Tên phiên bản và tag giúp con người nhận diện release, nhưng tag có thể bị di chuyển hoặc ghi đè. Để xác định chính xác nội dung đang chạy, marker nên chứa digest bất biến của artifact.

Metadata nên bao gồm:

- Tên service và loại artifact.
- Artifact version/tag để đọc dễ dàng.
- Digest đầy đủ, ví dụ `sha256:...`.
- Source repository và commit/revision.
- Build execution ID và provenance reference nếu có.
- Config/manifest revision được áp dụng cùng artifact.
- Release ID và deployment ID.

Với OCI image, nên ghi image reference theo digest, ví dụ:

```text
registry.example.com/orders-api@sha256:0123...abcd
```

Nếu marker chỉ ghi `orders-api:2.5.0`, người điều tra có thể không biết chính xác nội dung nào được deploy nếu tag đã bị thay đổi. Digest liên kết marker với artifact đã kiểm thử và triển khai. Source revision bổ sung khả năng truy vết về code, còn config revision cho biết cấu hình nào đã ảnh hưởng hành vi runtime.

## 4. Thời điểm nào cần được ghi nhận?

Một lần triển khai thường có nhiều mốc quan trọng. Chỉ ghi thời điểm pipeline bắt đầu hoặc job kết thúc sẽ không phản ánh đầy đủ lúc traffic thực sự chuyển sang phiên bản mới.

Các mốc thường cần:

1. `deployment.requested`: yêu cầu triển khai được tạo.
2. `deployment.started`: hệ thống bắt đầu thay đổi target.
3. `deployment.artifact_applied`: artifact đã được áp dụng lên một nhóm workload.
4. `deployment.ready`: workload mới đạt readiness theo điều kiện đã định.
5. `deployment.traffic_shifted`: traffic được chuyển một phần hoặc toàn bộ.
6. `deployment.completed`: rollout kết thúc theo trạng thái đã xác minh.
7. `deployment.failed` hoặc `deployment.cancelled`: rollout dừng hoặc thất bại.
8. `deployment.rollback_started` và `deployment.rollback_completed`: các mốc phục hồi riêng.

Với canary, ghi từng lần thay đổi traffic weight, chẳng hạn 5%, 10%, 25%, 50% và 100%. Với rolling update, ghi thời điểm bắt đầu, từng phase quan trọng và thời điểm hoàn tất. Với blue-green, ghi cả lúc green sẵn sàng, lúc cutover và lúc blue bắt đầu drain.

Thời điểm `started` không đồng nghĩa thời điểm người dùng bắt đầu nhận phiên bản mới. Khi phân tích tương quan, mốc traffic switch hoặc thời điểm instance bắt đầu phục vụ thường có ý nghĩa hơn mốc pipeline khởi chạy.

## 5. Thiết kế schema cho change marker

Change event cần có schema nhất quán để dashboard, log platform và công cụ phân tích có thể xử lý tự động.

Các trường khuyến nghị:

| Trường | Mục đích | Ví dụ |
|---|---|---|
| `event_id` | Định danh duy nhất của sự kiện | `evt-9f12` |
| `event_name` | Loại thay đổi | `deployment.traffic_shifted` |
| `event_time` | Thời điểm sự kiện thực sự xảy ra | `2026-12-02T09:15:30Z` |
| `recorded_at` | Thời điểm hệ thống nhận/ghi sự kiện | `2026-12-02T09:15:31Z` |
| `service` | Service bị tác động | `orders-api` |
| `environment` | Môi trường | `production` |
| `region` / `cluster` | Phạm vi triển khai | `ap-southeast-1` |
| `release_id` | Release logic | `rel-orders-2026-12-02-04` |
| `deployment_id` | Lần deploy cụ thể | `prod-orders-042` |
| `execution_id` | Pipeline execution | `run-8421` |
| `artifact_digest` | Nội dung artifact bất biến | `sha256:...` |
| `source_revision` | Commit hoặc source revision | `a1b2c3d` |
| `config_revision` | Phiên bản cấu hình | `orders-prod-r18` |
| `phase` | Giai đoạn rollout | `canary`, `full` |
| `traffic_weight` | Tỷ lệ traffic nếu có | `10` |
| `status` | Kết quả sự kiện | `started`, `succeeded`, `failed` |
| `actor` | Người hoặc workload khởi tạo | `release-bot` |
| `change_reference` | Ticket/change record nếu có | `CHG-1042` |

Ví dụ JSON:

```json
{
  "event_id": "evt-9f12",
  "event_name": "deployment.traffic_shifted",
  "event_time": "2026-12-02T09:15:30Z",
  "recorded_at": "2026-12-02T09:15:31Z",
  "service": "orders-api",
  "environment": "production",
  "region": "ap-southeast-1",
  "release_id": "rel-orders-2026-12-02-04",
  "deployment_id": "prod-orders-042",
  "execution_id": "run-8421",
  "artifact_digest": "sha256:example-digest",
  "source_revision": "a1b2c3d",
  "config_revision": "orders-prod-r18",
  "phase": "canary",
  "traffic_weight": 10,
  "status": "succeeded",
  "actor": "release-bot"
}
```

Schema thực tế cần được version hóa. Các trường định danh nên giữ kiểu và ý nghĩa ổn định; trường tùy chọn có thể được thêm mà không làm parser cũ lỗi. Không đưa secret, token hoặc dữ liệu người dùng vào marker.

## 6. Phân biệt event time và ingestion time

Trong hệ thống phân tán, sự kiện có thể xảy ra ở runner hoặc control plane rồi tới hệ thống observability sau vài giây hoặc lâu hơn. Vì vậy, cần phân biệt:

- **Event time:** thời điểm hành động thực sự xảy ra ở hệ thống nguồn.
- **Ingestion/recorded time:** thời điểm nền tảng nhận và lưu sự kiện.
- **Processing time:** thời điểm hệ thống xử lý hoặc hiển thị sự kiện.

Nếu chỉ dùng thời điểm ingest, sự kiện có thể xuất hiện trên dashboard trễ so với lúc traffic đã chuyển. Khi so sánh với metric, nên dùng event time và ghi thêm recorded time để nhận biết độ trễ ingest.

Các hệ thống nguồn cần đồng bộ đồng hồ bằng cơ chế phù hợp, ghi timestamp UTC và giữ độ chính xác đủ cho phân tích. Đồng hồ không đồng bộ có thể làm marker xuất hiện trước hoặc sau metric sai lệch. Với phép đo duration trong cùng process, nên dùng monotonic clock; timestamp wall-clock phù hợp để liên kết giữa các hệ thống.

## 7. Phát marker tự động từ CI/CD

Marker nên được tạo từ pipeline hoặc deployment controller dựa trên trạng thái thực tế, thay vì yêu cầu người vận hành ghi chú thủ công sau khi deploy.

Một luồng tự động có thể là:

1. Pipeline tạo release/deployment ID và ghi metadata về source, artifact digest, config revision, actor và target.
2. Khi yêu cầu deploy được chấp nhận, phát `deployment.started`.
3. Khi workload được cập nhật, phát event kèm số replica/target đã áp dụng.
4. Khi readiness đạt, phát `deployment.ready`.
5. Khi routing thay đổi, phát `deployment.traffic_shifted` với tỷ lệ trước/sau.
6. Khi verification kết thúc, phát `deployment.completed` hoặc `deployment.failed`.
7. Lưu các event vào release record và gửi tới hệ thống observability.

Không nên phát marker `completed` chỉ vì lệnh deploy trả exit code 0. Phải chờ trạng thái workload và các gate hậu triển khai đạt theo policy. Nếu pipeline mất kết nối nhưng deployment vẫn tiếp tục ở control plane, cần đối soát trạng thái rồi mới phát event kết quả cuối.

## 8. Ví dụ tích hợp marker trong pipeline

Pseudocode minh họa cách phát sự kiện theo các mốc:

```text
deployment = create_deployment_record(
    service = "orders-api",
    environment = "production",
    artifact_digest = image_digest,
    source_revision = commit_sha,
    config_revision = config_revision
)

emit_change_event("deployment.started", deployment)

apply_artifact(image_digest)
emit_change_event("deployment.artifact_applied", deployment)

wait_until_ready()
emit_change_event("deployment.ready", deployment)

shift_traffic(weight = 10)
emit_change_event("deployment.traffic_shifted", deployment, weight = 10)

verify_runtime_and_business_signals()
emit_change_event("deployment.completed", deployment)
```

Đây là pseudocode, không phải API của một CI/CD engine cụ thể. Trong triển khai thật, mỗi event cần có `event_id` duy nhất, retry có idempotency và kết quả phản ánh trạng thái đã đọc từ hệ thống đích. Nếu việc gửi event thất bại, pipeline nên có cơ chế outbox hoặc reconciliation để không mất dấu mốc thay đổi.

## 9. Đưa deployment marker lên dashboard

Dashboard nên hiển thị marker trên cùng dòng thời gian với metric mà nhóm dùng để đánh giá release. Ví dụ, error rate, request latency, throughput, CPU, memory, queue lag và tỷ lệ transaction thành công có thể được hiển thị cùng mốc traffic switch.

Một dashboard hữu ích nên cho phép:

- Lọc theo service, environment, region và cluster.
- Hiển thị release ID, deployment ID và artifact digest khi chọn marker.
- Xem source revision, config revision và link tới pipeline/evidence.
- Phân biệt deploy bắt đầu, traffic switch, hoàn tất và rollback.
- So sánh metric trước và sau một deployment.
- Xem nhiều deployment nếu rollout theo region hoặc tenant.
- Mở log/trace liên quan trong cùng cửa sổ thời gian.

Marker không nên che khuất dữ liệu metric hoặc hiển thị quá dày. Dashboard có thể nhóm event theo deployment và chỉ mở chi tiết khi người dùng chọn. Với hệ thống triển khai thường xuyên, nên có filter theo service/environment và giới hạn số marker trên mỗi panel.

## 10. Liên kết marker với metric, log và trace

Mỗi loại telemetry cung cấp một phần bằng chứng:

- **Metric:** cho thấy xu hướng và mức độ thay đổi, ví dụ p95 latency hoặc error rate tăng sau cutover.
- **Log:** cho biết lỗi cụ thể và ngữ cảnh request/process.
- **Trace:** chỉ ra request đi qua thành phần nào và span nào phát sinh latency hoặc lỗi.
- **Change marker:** cho biết deployment/config/migration nào xảy ra vào thời điểm tương ứng.
- **Release evidence:** liên kết marker với digest, source, approval và test result.

Marker nên mang các ID có thể dùng để mở hồ sơ release hoặc truy vấn log. Không nên đưa mọi ID duy nhất vào label metric vì có thể làm cardinality tăng cao. Các hệ thống metrics thường phù hợp với label có tập giá trị giới hạn như service, environment, region và version; deployment ID có thể được giữ trong event/log hoặc annotation.

Khi điều tra, bắt đầu bằng metric để xác định khoảng thời gian bất thường, mở marker gần nhất để biết thay đổi nào xảy ra, sau đó truy vấn log/trace theo service, version, deployment và request context. Cần kiểm tra xem thay đổi có thực sự tác động tới nhóm request bị lỗi hay chỉ trùng thời điểm.

## 11. Gắn danh tính phiên bản vào telemetry runtime

Ngoài marker một lần, workload đang chạy nên phát metadata nhận diện phiên bản để metric, log và trace có thể phân biệt instance cũ và mới.

Các thuộc tính thường hữu ích:

- Service name và service namespace.
- Service version hoặc release version.
- Deployment environment.
- Cloud region, cluster, namespace và workload identity.
- Artifact digest hoặc image reference theo digest ở log/resource metadata.
- Source revision và config revision nếu có thể cung cấp an toàn.

Các chuẩn telemetry như OpenTelemetry có semantic conventions cho resource attributes. Nên dùng tên thuộc tính theo phiên bản convention và SDK đang áp dụng; tránh tự tạo nhiều tên khác nhau cho cùng một khái niệm. Không phải mọi thuộc tính đều nên trở thành metric label. Digest dài hoặc deployment ID duy nhất thường phù hợp với log, trace resource hoặc event metadata hơn là nhãn metric có cardinality cao.

Nếu một service có nhiều replica chạy nhiều phiên bản trong rolling update, metadata runtime giúp phân tách error rate và latency theo `service.version` hoặc release group. Điều này giúp phát hiện một phiên bản gây lỗi dù metric tổng hợp của service vẫn có vẻ bình thường.

## 12. Đánh dấu thay đổi cấu hình, feature flag và migration

Không phải mọi thay đổi runtime đều là deploy artifact. Cấu hình, secret reference, feature flag, database migration và routing rule có thể thay đổi hành vi mà không đổi image.

Nên phát change event riêng cho:

- `configuration.changed`: config revision trước/sau, phạm vi và actor.
- `feature_flag.changed`: flag key, trạng thái/variant trước/sau, cohort hoặc phạm vi áp dụng.
- `database_migration.started/completed`: migration ID/version, database target và kết quả.
- `traffic_policy.changed`: routing rule, weight hoặc target group trước/sau.
- `secret_reference.rotated`: secret reference/version đã đổi, không ghi secret value.
- `infrastructure.changed`: resource hoặc policy hạ tầng đã được cập nhật.

Các event cần cùng schema định danh và thời gian để dashboard có thể hiển thị chung. Tuy nhiên, phải giữ loại thay đổi rõ ràng để người điều tra không nhầm một config change với deployment artifact mới.

## 13. Marker cho canary và rollout nhiều giai đoạn

Với canary, một marker chung ở đầu và cuối rollout không đủ để hiểu thời điểm từng nhóm người dùng nhận phiên bản mới. Mỗi lần thay đổi traffic weight hoặc cohort nên có event riêng.

Ví dụ chuỗi event:

| Thời điểm | Phase | Traffic vào phiên bản mới | Điều cần theo dõi |
|---|---|---:|---|
| T0 | Artifact applied | 0% | Readiness và lỗi khởi động |
| T1 | Canary | 5% | Error rate, latency và luồng nghiệp vụ |
| T2 | Expanded canary | 10% | Chênh lệch với baseline và nhóm đối chứng |
| T3 | Progressive rollout | 50% | Capacity, dependency và tỷ lệ lỗi theo version |
| T4 | Full rollout | 100% | SLO, transaction success và backlog |
| T5 | Completed | 100% | Kết quả xác minh và trạng thái cuối |

Nếu một phase bị dừng, marker cần ghi `failed`, `paused` hoặc `cancelled` cùng lý do. Nếu rollback, phát sự kiện mới liên kết với deployment gốc, không sửa marker cũ để làm như rollout chưa từng xảy ra.

## 14. Marker cho multi-region và rollout phân tán

Triển khai toàn cầu thường diễn ra theo region, cluster hoặc cell. Một release có thể bắt đầu ở region A, được xác minh rồi mới tiếp tục region B. Nếu chỉ phát một marker ở cấp service, nhóm có thể bỏ sót việc một region vẫn chạy phiên bản cũ.

Thiết kế nên có:

- Một `release_id` chung cho lần phát hành logic.
- Một `deployment_id` riêng cho từng target hoặc region.
- Artifact digest và config revision ở từng target.
- Event time cho từng lần bắt đầu, traffic switch và hoàn tất.
- Trạng thái rollout độc lập theo region.
- Quan hệ parent/child hoặc correlation ID để tổng hợp toàn release.
- Metric theo region và version để so sánh ảnh hưởng.

Nếu region B bị trì hoãn, trạng thái release tổng thể nên phản ánh `partially_deployed` hoặc trạng thái tương đương. Không nên ghi release `completed` khi chỉ một phần target đã hoàn tất.

## 15. Xác định cửa sổ so sánh trước và sau deployment

So sánh metric trước/sau cần chọn cửa sổ đủ đại diện. Nếu chọn quá ngắn, kết quả có thể bị ảnh hưởng bởi dao động ngẫu nhiên; nếu quá dài, thay đổi tải, chiến dịch hoặc sự kiện khác có thể làm nhiễu.

Hãy cân nhắc:

- Chu kỳ traffic theo giờ/ngày và mùa vụ.
- Thời gian warm-up, cache cold start và autoscaling.
- Độ trễ của metric aggregation và ingestion.
- Batch job hoặc tác vụ định kỳ chạy sau deployment.
- Thời gian đủ để quan sát các luồng nghiệp vụ quan trọng.
- Sự khác nhau giữa ngày thường, cuối tuần và đợt tải cao.
- Thay đổi khác diễn ra trong cùng khoảng thời gian.

Nên dùng baseline tương đương, có thể cùng khung giờ hoặc nhóm đối chứng, thay vì chỉ so sánh một điểm trước và một điểm sau. Với canary, so sánh nhóm canary và nhóm control dưới cùng điều kiện sẽ hữu ích hơn so sánh hai khoảng thời gian có tải khác nhau.

## 16. Dùng marker trong cảnh báo và incident response

Change marker có thể làm giàu alert bằng thông tin deployment gần nhất. Ví dụ, alert error rate tăng có thể hiển thị release ID, artifact digest và deployment ID mới nhất của service.

Một quy trình phản ứng có thể là:

1. Alert phát hiện SLO hoặc metric vượt ngưỡng.
2. Dashboard xác định thời điểm bắt đầu bất thường.
3. Change timeline hiển thị deploy/config/migration gần thời điểm đó.
4. Người trực kiểm tra phạm vi: service, region, version và cohort bị ảnh hưởng.
5. Log/trace xác minh lỗi tập trung ở artifact/version mới hay dependency chung.
6. Nhóm quyết định pause rollout, rollback, roll-forward hoặc xử lý dependency.
7. Phát marker cho hành động phục hồi và xác minh metric sau hành động.

Không nên tự động rollback chỉ vì alert xảy ra gần marker. Một dependency bên ngoài có thể lỗi cùng thời điểm; rollback có thể không giải quyết nguyên nhân và còn tạo thêm thay đổi. Tự động hóa quyết định cần dựa trên tín hiệu, ngưỡng và điều kiện an toàn đã được kiểm chứng.

## 17. Bảo vệ dữ liệu trong change event

Marker thường được gửi tới hệ thống log/observability có nhiều người truy cập. Chỉ ghi metadata cần thiết để truy vết thay đổi.

Không đưa vào marker:

- Secret value, access token, private key hoặc nội dung credential.
- Nội dung file cấu hình có trường nhạy cảm.
- Payload request/response hoặc dữ liệu cá nhân.
- Thông tin nội bộ không cần thiết để xác định deployment.
- Lệnh shell có thể chứa password hoặc token trong tham số.

Thay vào đó, ghi config revision, secret reference/version, resource ID hoặc link tới evidence store có kiểm soát. Cần xác thực nguồn phát event để tránh người dùng không được phép tạo marker giả hoặc sửa timeline. Hạn chế quyền ghi, ghi audit và dùng schema validation cho change event.

## 18. Xử lý marker thiếu, trùng hoặc đến muộn

Hệ thống observability có thể nhận event nhiều lần do retry hoặc nhận trễ do network. Pipeline cũng có thể kết thúc bất thường trước khi gửi marker cuối.

Các biện pháp:

- Dùng `event_id` ổn định để deduplicate khi gửi lại cùng một sự kiện.
- Ghi `event_time` và `recorded_at` để nhận diện event đến muộn.
- Dùng outbox hoặc hàng đợi bền vững để không mất event khi pipeline bị ngắt.
- Có reconciliation job đối chiếu deployment record với marker đã ingest.
- Phát trạng thái `unknown`/`in_progress` nếu chưa xác định được kết quả thay vì tự kết luận thành công.
- Giữ event gốc bất biến; nếu cần sửa thông tin, phát correction event có liên kết tới event trước.
- Cảnh báo khi deployment record có nhưng marker thiếu hoặc digest không khớp.

Nếu một event `deployment.completed` đến trước `deployment.started` do độ trễ ingest, hệ thống nên sắp xếp theo event time hoặc quan hệ sự kiện thay vì dựa hoàn toàn vào thứ tự nhận. Cần giữ khả năng xử lý event trễ và không làm sai lịch sử thay đổi.

## 19. Ví dụ: phát hiện lỗi sau khi traffic switch

Giả sử `orders-api` phiên bản `2.5.0` được triển khai lên production. Canary bắt đầu với 10% traffic lúc 09:15 UTC. Đến 09:18 UTC, p95 latency tăng từ 180 ms lên 620 ms và tỷ lệ timeout tăng ở một region.

Nhờ marker, nhóm có thể:

1. Mở change timeline và xác định `deployment.traffic_shifted` tại 09:15 UTC.
2. Kiểm tra marker cho thấy digest mới là `sha256:0123...abcd`, source revision `a1b2c3d` và config revision `orders-prod-r18`.
3. Lọc metric theo `service.version` và region để xác nhận lỗi tập trung ở canary.
4. Mở trace để xác định span gọi inventory service tăng latency.
5. Đối chiếu log và marker của dependency để xem có config/deploy khác cùng thời điểm.
6. Pause tăng traffic, sau đó quyết định rollback hoặc khắc phục dependency theo bằng chứng.
7. Phát marker `deployment.rollback_started` và `deployment.rollback_completed` nếu thực hiện rollback.
8. So sánh metric sau phục hồi và ghi lại kết quả incident.

Marker giúp thu hẹp thời gian điều tra và xác định artifact/config cần kiểm tra. Nó không tự chứng minh phiên bản mới gây ra latency; trace và metric theo dependency cung cấp bằng chứng về đường xử lý thực tế.

## 20. Checklist đánh dấu deployment và liên kết artifact

**Định danh**

- [ ] Có release ID, deployment ID và execution ID phù hợp.
- [ ] Marker chứa service, environment, region/cluster và target bị tác động.
- [ ] Artifact được nhận diện bằng digest bất biến.
- [ ] Có source revision và config revision.
- [ ] Có actor hoặc workload identity và change reference nếu có.

**Thời gian và trạng thái**

- [ ] Ghi event time UTC và recorded/ingestion time khi cần.
- [ ] Phân biệt requested, started, ready, traffic shifted và completed.
- [ ] Canary/rolling/multi-region có marker cho từng phase/target.
- [ ] Partial success, failed, cancelled và unknown được biểu diễn rõ.
- [ ] Rollback tạo event riêng và liên kết deployment ban đầu.

**Tích hợp observability**

- [ ] CI/CD hoặc controller phát marker tự động từ trạng thái thực tế.
- [ ] Dashboard hiển thị marker cùng metric quan trọng.
- [ ] Có thể mở release evidence, log và trace từ marker.
- [ ] Runtime telemetry nhận diện service version/environment.
- [ ] Không dùng ID duy nhất làm metric label có cardinality cao.
- [ ] Có deduplication, outbox hoặc reconciliation cho event trùng/thiếu/trễ.

**Bảo mật và vận hành**

- [ ] Marker không chứa secret hoặc payload nhạy cảm.
- [ ] Nguồn phát event được xác thực và quyền ghi được giới hạn.
- [ ] Schema change event có version và validation.
- [ ] Có retention, audit và quy trình sửa sai bằng correction event.
- [ ] Nhóm vận hành biết cách dùng timeline khi điều tra incident.

## 21. Những sai lầm thường gặp

- **Chỉ ghi thời điểm pipeline bắt đầu:** không biết lúc nào workload hoặc traffic thực sự chuyển phiên bản.
- **Chỉ ghi tag:** tag có thể thay đổi và không nhận diện chính xác artifact.
- **Dùng một marker cho mọi region:** che giấu rollout một phần hoặc region còn phiên bản cũ.
- **Ghi completed khi lệnh deploy trả thành công:** bỏ qua readiness, traffic switch và verification.
- **Không đánh dấu config/migration/feature flag:** bỏ sót thay đổi có thể gây lỗi dù artifact không đổi.
- **Dùng deployment ID làm metric label không giới hạn:** tạo cardinality cao và tăng chi phí metrics.
- **Coi marker là bằng chứng nhân quả:** sự kiện gần nhau về thời gian chưa chứng minh thay đổi gây ra lỗi.
- **Sửa marker cũ thay vì phát correction event:** làm mất lịch sử và khó kiểm toán.
- **Không xử lý event trùng hoặc đến muộn:** timeline có thể sai thứ tự hoặc hiển thị nhiều lần.
- **Ghi secret/config đầy đủ vào event:** biến observability thành kênh rò rỉ thông tin.
- **Không liên kết rollback với deployment gốc:** khó xác định phiên bản nào được thay thế và khi nào phục hồi.

Deployment marker có giá trị khi mô tả đúng thời điểm thay đổi có hiệu lực và liên kết được với artifact/config thực tế. Hãy phát sự kiện tự động cho từng phase, dùng digest bất biến, ghi rõ target và trạng thái, rồi hiển thị marker cùng metric, log và trace. Khi timeline giữ được cả deploy, config change, traffic switch và rollback, nhóm có thể điều tra nhanh hơn và đánh giá release bằng bằng chứng theo đúng phạm vi bị tác động.
