# Hiển thị riêng trạng thái pipeline, đồng bộ và sức khỏe ứng dụng

Internal Developer Platform (IDP) giúp lập trình viên tạo dịch vụ, triển khai phần mềm và theo dõi hoạt động qua những lộ trình chuẩn. Trên trang của một dịch vụ, người dùng thường muốn biết bản phát hành đã chạy đến đâu, môi trường đã nhận đúng phiên bản mong muốn chưa và ứng dụng hiện có phục vụ tốt hay không. Ba câu hỏi này liên quan với nhau nhưng phản ánh ba trạng thái khác nhau: **trạng thái pipeline**, **trạng thái đồng bộ triển khai** và **sức khỏe ứng dụng khi chạy**.

Nếu giao diện gộp cả ba thành một nhãn “Deploy thành công” hoặc một đèn xanh duy nhất, người dùng có thể hiểu sai tình hình. Pipeline có thể hoàn tất nhưng controller chưa đồng bộ cấu hình; môi trường có thể đã đồng bộ đúng manifest nhưng ứng dụng đang trả lỗi; ứng dụng có thể vẫn khỏe dù pipeline triển khai phiên bản mới thất bại vì phiên bản cũ tiếp tục chạy. IDP cần hiển thị từng khía cạnh với định nghĩa, nguồn dữ liệu, thời điểm cập nhật và liên kết điều tra rõ ràng.

## 1. Phân biệt ba loại trạng thái

Ba loại trạng thái trả lời ba câu hỏi riêng:

| Loại trạng thái | Câu hỏi | Nguồn dữ liệu điển hình | Ví dụ |
|---|---|---|---|
| Pipeline execution | Công việc build, test, package hoặc deploy đã chạy đến đâu? | CI/CD pipeline và job runner | Queued, Running, Succeeded, Failed, Canceled |
| Deployment sync | Trạng thái thực tế của môi trường có khớp với trạng thái mong muốn không? | GitOps controller, deployment controller hoặc reconciliation engine | Synced, OutOfSync, Progressing, Unknown |
| Application health | Ứng dụng đang phục vụ request và đáp ứng mục tiêu vận hành ra sao? | Runtime metrics, probes, logs, traces, SLO và alerting | Healthy, Degraded, Unavailable, Unknown |

**Pipeline execution** mô tả một lần chạy cụ thể. Nó cho biết các bước như checkout, build, test, scan, publish artifact, approval và deploy có hoàn tất hay không. Kết quả pipeline không tự chứng minh workload đang chạy đúng.

**Deployment sync** mô tả quan hệ giữa cấu hình mong muốn (desired state) và cấu hình được quan sát ở môi trường (observed state). Một hệ thống GitOps hoặc deployment controller liên tục đối chiếu hai phía và thực hiện reconciliation. Trạng thái synced thường cho biết các đối tượng được quản lý đã khớp với nguồn mong muốn theo phạm vi controller theo dõi; nó không chứng minh ứng dụng không có lỗi nghiệp vụ.

**Application health** mô tả khả năng phục vụ thực tế. Nó có thể dựa trên readiness, error rate, latency, saturation, availability, SLI/SLO và incident. Một pod có thể `Ready` nhưng API vẫn trả kết quả nghiệp vụ sai; vì vậy health cần được đánh giá theo nhiều tín hiệu phù hợp với dịch vụ.

## 2. Vì sao không nên gộp thành một trạng thái duy nhất

Các trạng thái có thể khác nhau mà không mâu thuẫn. Ví dụ:

- Pipeline `Succeeded`, sync `OutOfSync`: pipeline đã build và phát hành artifact nhưng cấu hình chưa được controller áp dụng hoặc có thay đổi ngoài luồng.
- Pipeline `Failed`, sync `Synced`, health `Healthy`: lần triển khai mới thất bại nhưng môi trường vẫn chạy đúng phiên bản trước đó.
- Pipeline `Succeeded`, sync `Synced`, health `Degraded`: cấu hình mới đã được áp dụng nhưng ứng dụng có lỗi hoặc không đạt SLO.
- Pipeline `Running`, sync `Synced`, health `Healthy`: pipeline đang chạy một công việc khác, trong khi phiên bản hiện tại vẫn được đồng bộ và phục vụ tốt.
- Pipeline `Succeeded`, sync `Progressing`, health `Unknown`: deploy job đã gửi thay đổi, controller đang rollout và chưa đủ dữ liệu để đánh giá ứng dụng.

Một nhãn tổng hợp có thể hữu ích cho trang tổng quan, nhưng cần được tính từ các trạng thái thành phần theo quy tắc công khai. Không được biến trạng thái thiếu dữ liệu thành thành công hoặc coi pipeline xanh là bằng chứng duy nhất rằng ứng dụng đang khỏe.

## 3. Mô hình hóa trạng thái pipeline

Pipeline thường có trạng thái ở cấp lần chạy và ở cấp từng stage/job. IDP nên hiển thị cả kết quả tổng thể lẫn bước đang chạy hoặc thất bại để người dùng biết cần hành động ở đâu.

Một tập trạng thái phổ biến:

| Trạng thái | Ý nghĩa | Cách hiển thị |
|---|---|---|
| `queued` | Đã tiếp nhận nhưng đang chờ runner hoặc slot | Đang chờ chạy |
| `running` | Pipeline hoặc job đang thực thi | Đang chạy, kèm stage hiện tại |
| `succeeded` | Tất cả bước bắt buộc đã hoàn tất thành công | Hoàn tất |
| `failed` | Có bước bắt buộc thất bại | Thất bại, kèm stage và liên kết log |
| `canceled` | Lần chạy bị hủy | Đã hủy |
| `skipped` | Bước không được chạy theo điều kiện | Đã bỏ qua, có lý do nếu cần |
| `timed_out` | Vượt thời gian tối đa | Hết thời gian chờ |
| `waiting_approval` | Đang chờ quyết định phê duyệt | Chờ phê duyệt |

Tên trạng thái nội bộ có thể khác nhau giữa các CI/CD provider. Adapter của IDP cần ánh xạ về một mô hình chuẩn nhưng giữ lại trạng thái gốc, provider, run ID và liên kết nguồn để hỗ trợ điều tra. Không nên ánh xạ mọi trạng thái không nhận diện thành `succeeded` hoặc `failed`; cần có `unknown` hoặc `unsupported` để biểu thị adapter chưa hiểu trạng thái.

Một lần chạy pipeline cần được gắn với commit SHA, branch hoặc tag, artifact digest, môi trường đích, người hoặc workload khởi chạy, thời điểm bắt đầu/kết thúc và phiên bản pipeline definition. Nhờ đó người dùng có thể xác định chính xác lần chạy nào tạo ra artifact đang được triển khai.

## 4. Mô hình hóa trạng thái đồng bộ triển khai

Trạng thái sync cho biết controller đã quan sát và áp dụng desired state đến đâu. Nó thường liên quan đến một môi trường hoặc một nhóm tài nguyên, không nhất thiết tương ứng một pipeline run duy nhất.

Các trạng thái khái niệm:

| Trạng thái | Ý nghĩa | Hành động thường gặp |
|---|---|---|
| `synced` | Tài nguyên được quản lý khớp với desired state đã chọn | Theo dõi rollout và application health |
| `out_of_sync` | Có khác biệt giữa desired và observed state | Xem diff, xác định thay đổi và reconcile theo policy |
| `progressing` | Controller đang áp dụng hoặc chờ rollout hoàn tất | Theo dõi tiến độ, điều kiện và timeout |
| `degraded` | Một hoặc nhiều tài nguyên không đạt điều kiện vận hành của controller | Kiểm tra resource condition và sự kiện liên quan |
| `suspended` | Reconciliation đang bị tạm dừng theo cấu hình | Xác định lý do và người có quyền tiếp tục |
| `unknown` | Không đủ dữ liệu hoặc controller không thể xác định trạng thái | Kiểm tra kết nối, quyền và lần quan sát gần nhất |

Tên và semantics chính xác phụ thuộc công cụ triển khai. Ví dụ, một GitOps controller có thể tách riêng sync status và health status của resource. IDP cần giữ hai chiều này nếu nguồn cung cấp, không nên gộp `Synced` và `Healthy` thành cùng một khái niệm.

`OutOfSync` cũng không nhất thiết là sự cố. Nó có thể xuất hiện ngay sau khi commit mới được merge, trước khi controller reconcile; hoặc do một thay đổi thủ công ngoài Git. Giao diện nên cho biết desired revision, observed revision, thời điểm phát hiện diff và nguồn thay đổi nếu xác định được.

## 5. Mô hình hóa sức khỏe ứng dụng

Application health cần phản ánh khả năng phục vụ và mục tiêu của ứng dụng, không chỉ trạng thái tài nguyên. Một mô hình có thể kết hợp nhiều tín hiệu:

- **Readiness:** instance có thể nhận traffic không?
- **Liveness:** tiến trình có đang ở trạng thái cần khởi động lại không?
- **Startup:** ứng dụng đã hoàn tất khởi động chưa?
- **Availability:** tỷ lệ request thành công hoặc thời gian dịch vụ sẵn sàng là bao nhiêu?
- **Latency:** thời gian phản hồi ở percentile quan trọng có nằm trong mục tiêu không?
- **Error rate:** tỷ lệ lỗi theo loại request hoặc chức năng có vượt ngưỡng không?
- **Saturation:** CPU, memory, connection pool, queue hoặc tài nguyên phụ thuộc có gần cạn không?
- **SLO/error budget:** dịch vụ có đang đáp ứng mục tiêu trong cửa sổ đánh giá không?

Không phải dịch vụ nào cũng cần cùng bộ tín hiệu. Một worker nền có thể cần theo dõi queue lag và tuổi message lâu nhất; API đồng bộ cần latency và error rate; dịch vụ xử lý batch cần thời gian hoàn thành và tỷ lệ job lỗi. Owner của ứng dụng cần xác định các tín hiệu có ý nghĩa với người dùng và vận hành.

## 6. Phân biệt trạng thái resource với trạng thái ứng dụng

Một ứng dụng thường gồm nhiều resource: Deployment, ReplicaSet, Pod, Service, Ingress, ConfigMap, Secret reference và các dịch vụ phụ trợ. Một resource có thể healthy trong khi một resource khác lỗi. IDP nên cho phép xem trạng thái ở cấp ứng dụng và drill down đến từng thành phần.

Ví dụ:

| Tín hiệu | Quan sát | Ý nghĩa |
|---|---|---|
| Deployment rollout | 3/3 replicas updated | Các replica mới đã được tạo theo mong muốn |
| Pod readiness | 3/3 Ready | Các pod báo sẵn sàng nhận traffic |
| Service endpoint | Có endpoint hợp lệ | Service có backend để định tuyến |
| API availability | 99.2% trong 30 phút | Có thể thấp hơn mục tiêu SLO dù pod đều Ready |
| API latency p95 | 1.8 giây, mục tiêu 500 ms | Trải nghiệm phản hồi đang suy giảm |

Trong ví dụ, resource-level health có vẻ tốt nhưng application health đang degraded vì latency và availability. Giao diện cần thể hiện tín hiệu nào tạo ra kết luận, không chỉ đưa ra một đèn đỏ không giải thích.

## 7. Xác định nguồn có thẩm quyền cho từng trạng thái

Mỗi loại trạng thái cần một nguồn có thẩm quyền. Nếu nhiều hệ thống cùng phát ra tín hiệu, cần quy định nguồn nào là chính và cách xử lý xung đột.

| Dữ liệu | Nguồn chính thường gặp | IDP nên lưu hoặc hiển thị |
|---|---|---|
| Pipeline run và stage | CI/CD provider | Run ID, status chuẩn hóa, stage, commit, artifact digest, timestamps, source URL |
| Desired revision | Git repository hoặc release manifest | Commit/tag/version được chọn cho môi trường |
| Sync state | GitOps/deployment controller | Sync status, observed revision, diff summary, controller timestamp |
| Rollout/resource condition | Kubernetes hoặc runtime controller | Desired/ready replicas, resource conditions, events |
| Application health | Monitoring/observability và SLO service | Availability, latency, error rate, saturation, health summary |
| Incident | Incident management | Incident ID, severity, status và owner |

Service catalog có thể tổng hợp các dữ liệu này thành một trang dịch vụ, nhưng cần giữ nguồn, thời điểm quan sát và liên kết gốc. Không nên cho phép người dùng sửa tay pipeline status, sync status hoặc health summary trong catalog. Nếu cần override hoặc maintenance window, phải dùng quy trình có audit và chỉ ảnh hưởng cách diễn giải theo quy tắc được công bố.

## 8. Liên kết các trạng thái bằng định danh phát hành

Muốn giải thích quan hệ giữa pipeline, deployment và health, cần liên kết chúng bằng các định danh ổn định. Tên branch hoặc tag không đủ vì có thể thay đổi.

Các định danh hữu ích:

- `serviceId`: định danh dịch vụ trong catalog.
- `environmentId`: định danh môi trường đích.
- `commitSha`: revision mã nguồn.
- `artifactDigest`: digest bất biến của image hoặc package.
- `pipelineRunId`: lần chạy tạo hoặc kiểm tra artifact.
- `deploymentId`: lần triển khai hoặc thay đổi desired state.
- `desiredRevision` và `observedRevision`: revision mong muốn và revision controller đã quan sát.
- `releaseId`: định danh phát hành xuyên suốt các hệ thống.

Ví dụ một release record:

```yaml
releaseId: rel-2026-12-01-0042
serviceId: svc-orders-api
environmentId: production
source:
  commitSha: 7d9f2a1c
pipeline:
  provider: ci-platform
  runId: run-8421
  status: succeeded
artifact:
  image: registry.example/orders-api
  digest: sha256:abcdef0123456789
deployment:
  desiredRevision: 7d9f2a1c
  observedRevision: 7d9f2a1c
  syncStatus: synced
health:
  status: degraded
  observedAt: "2026-12-01T09:45:00Z"
```

Đây là ví dụ cấu trúc tổng hợp. Các trường trạng thái cần được cập nhật từ hệ thống nguồn, không do một pipeline ghi một lần rồi coi là bất biến. Release record giúp nối các sự kiện nhưng không thay thế nguồn dữ liệu gốc.

## 9. Thiết kế trạng thái tổng hợp có quy tắc rõ ràng

Trang tổng quan có thể hiển thị một trạng thái phát hành tổng hợp để người dùng nhận biết nhanh. Tuy nhiên, quy tắc phải tôn trọng các trạng thái thành phần và không che giấu dữ liệu thiếu.

Một cách trình bày an toàn là tách ba chỉ báo song song:

```text
Pipeline       Hoàn tất       run-8421
Đồng bộ        Đã đồng bộ     revision 7d9f2a1c
Ứng dụng       Suy giảm       latency p95 vượt mục tiêu
```

Nếu vẫn cần một nhãn tổng thể, có thể dùng quy tắc ưu tiên như sau:

1. Nếu có tín hiệu health nghiêm trọng hoặc incident critical đang mở, tổng thể là “Cần chú ý” hoặc “Sự cố”.
2. Nếu deployment sync đang degraded hoặc out of sync quá ngưỡng, tổng thể là “Triển khai chưa ổn định”.
3. Nếu pipeline đang chạy hoặc chờ approval, tổng thể là “Đang xử lý”.
4. Chỉ hiển thị “Ổn định” khi dữ liệu sync và health đều mới, đạt tiêu chí đã định nghĩa và không có tín hiệu nghiêm trọng.
5. Nếu một nguồn quan trọng không có dữ liệu hoặc quá cũ, tổng thể phải biểu thị “Không đủ dữ liệu” hoặc cảnh báo freshness.

Thứ tự ưu tiên cụ thể cần phù hợp sản phẩm. Điểm quan trọng là trạng thái tổng hợp phải được giải thích và drill down được. Một lần pipeline thất bại không nhất thiết làm ứng dụng hiện tại unhealthy; nó nên được hiển thị riêng như kết quả phát hành thất bại.

## 10. Quản lý độ mới và trạng thái không xác định

Các hệ thống có thể cập nhật ở tốc độ khác nhau. CI/CD thường phát sự kiện khi stage đổi trạng thái; GitOps controller cập nhật sau chu kỳ reconcile; metrics có thể được scrape mỗi vài giây hoặc phút; SLO được tính theo cửa sổ dài hơn. Vì vậy, mỗi trạng thái cần có timestamp và freshness policy phù hợp.

Nên phân biệt:

- `observedAt`: thời điểm hệ thống nguồn quan sát trạng thái.
- `receivedAt`: thời điểm IDP nhận sự kiện hoặc phản hồi.
- `lastSuccessfulSyncAt`: thời điểm gần nhất đồng bộ thành công nếu có.
- `stale`: dữ liệu đã quá ngưỡng freshness.
- `unavailable`: không truy cập được nguồn.
- `unknown`: chưa đủ thông tin để kết luận.

Không được diễn giải `unknown` thành `healthy`, `succeeded` hoặc `synced`. Nếu controller mất kết nối, IDP có thể hiển thị trạng thái cuối cùng nhưng phải ghi rõ đó là dữ liệu cũ và thời điểm quan sát. Nếu sự kiện đến sai thứ tự, cần dùng event ID, sequence number hoặc source timestamp để tránh trạng thái cũ ghi đè trạng thái mới.

Freshness threshold nên khác nhau theo loại dữ liệu. Pipeline run đã kết thúc là một bản ghi lịch sử; trạng thái health cần cập nhật liên tục; sync state cần phản ánh chu kỳ reconcile. Giao diện cần nói rõ thời điểm cuối cùng của mỗi phần thay vì một timestamp chung cho toàn trang.

## 11. Trình bày tiến trình phát hành trong developer portal

Trang dịch vụ nên giúp người dùng nhanh chóng biết bản phát hành nào đang được tạo, phiên bản nào đang chạy và trạng thái hiện tại của môi trường. Một bố cục có thể gồm:

- **Release đang xử lý:** commit, artifact, người khởi chạy, pipeline stage và approval.
- **Deployment sync:** desired revision, observed revision, trạng thái controller và diff nếu có.
- **Application health:** availability, latency, error rate, SLO và incident liên quan.
- **Lịch sử:** các release gần đây, kết quả pipeline, rollout, rollback và thay đổi cấu hình.
- **Hành động:** mở log pipeline, xem diff, mở dashboard, xem incident hoặc thực hiện rollback nếu có quyền.

Nhãn trạng thái cần có văn bản và biểu tượng, không chỉ dựa vào màu sắc. Mỗi phần nên liên kết đến hệ thống nguồn với bộ lọc đúng service, environment và release. Nếu người dùng không có quyền xem log hoặc dashboard chi tiết, portal cần giải thích quyền được quản lý ở hệ thống nguồn.

## 12. Xử lý các tình huống trạng thái không đồng nhất

Một số tình huống thường gặp và cách giải thích:

| Pipeline | Sync | Health | Cách diễn giải và bước tiếp theo |
|---|---|---|---|
| Failed | Synced | Healthy | Release mới thất bại; môi trường vẫn chạy phiên bản trước. Xem stage lỗi và giữ nguyên trạng thái ứng dụng hiện tại |
| Succeeded | OutOfSync | Healthy | Artifact đã tạo nhưng desired state chưa được áp dụng hoặc có drift. Xem diff và controller events |
| Succeeded | Synced | Degraded | Triển khai đã được áp dụng nhưng ứng dụng suy giảm. Kiểm tra metrics, logs, traces và cân nhắc rollback |
| Succeeded | Progressing | Unknown | Controller đang rollout; chờ readiness và tín hiệu runtime trước khi kết luận |
| Running | Synced | Healthy | Pipeline đang thực hiện một công việc; môi trường hiện tại vẫn đồng bộ và khỏe |
| Unknown | Unknown | Unknown | Không đủ dữ liệu. Kiểm tra kết nối CI/CD, controller và observability trước khi thay đổi workload |

IDP nên đưa ra hành động dựa trên nguyên nhân cụ thể. Ví dụ, `OutOfSync` có thể cần xem diff trước khi reconcile; `Degraded` cần xem ứng dụng và resource condition; pipeline `Failed` cần mở stage log. Không nên cung cấp một nút “Retry all” hoặc “Rollback” chung mà không xác định đối tượng và tác động.

## 13. Phân biệt rollout, sync và health trong GitOps

Trong mô hình GitOps, Git hoặc release manifest lưu desired state. Controller quan sát repository và môi trường, sau đó reconcile để đưa observed state về desired state. Điều này tạo thêm một ranh giới quan trọng giữa pipeline và controller.

Một pipeline có thể chỉ cập nhật image digest trong Git repository. Khi commit được merge, pipeline kết thúc thành công. GitOps controller sau đó mới phát hiện revision mới, áp dụng manifest, chờ rollout và cập nhật sync/resource health. Do đó, pipeline hoàn tất thường là tín hiệu “đã gửi thay đổi đến nguồn desired state”, không phải “môi trường đã hoàn tất rollout”.

IDP nên hiển thị riêng:

1. Commit hoặc release manifest đã được cập nhật.
2. Controller đã quan sát revision đó chưa.
3. Sync/reconciliation đã hoàn tất chưa.
4. Resource rollout đã đạt số replica mong muốn chưa.
5. Application health và SLO sau triển khai ra sao.

Nếu có thay đổi thủ công ngoài Git, controller có thể phát hiện drift hoặc đưa cấu hình về desired state tùy chế độ hoạt động. Giao diện cần phân biệt drift được phép, drift ngoài luồng và thay đổi đang chờ reconcile.

## 14. Gắn health check sau triển khai với tiêu chí dịch vụ

Sau khi rollout hoàn tất, pipeline hoặc deployment controller có thể chạy smoke test và health gate. Health gate nên kiểm tra hành vi đại diện cho dịch vụ, không chỉ gọi một endpoint luôn trả HTTP 200.

Một bộ kiểm tra có thể gồm:

- Endpoint readiness hoặc health phù hợp với hợp đồng ứng dụng.
- Một số request tổng hợp đại diện cho luồng nghiệp vụ quan trọng.
- Error rate và latency trong cửa sổ quan sát sau triển khai.
- Tỷ lệ restart, OOM, crash loop hoặc lỗi kết nối phụ thuộc.
- SLO hoặc burn rate nếu dịch vụ có đủ dữ liệu.
- Incident hoặc alert nghiêm trọng phát sinh trong thời gian rollout.

Ngưỡng health gate cần được xác định theo loại dịch vụ và lưu trong cấu hình có phiên bản. Cửa sổ quan sát quá ngắn có thể bỏ sót lỗi; quá dài làm tăng thời gian phát hành. Với canary, có thể đánh giá từng bước traffic và tự động dừng hoặc rollback khi tín hiệu vượt ngưỡng đã định.

Health gate không nên được coi là bảo đảm tuyệt đối. Một smoke test thành công chỉ xác nhận một tập hành vi tại một thời điểm. Sau triển khai vẫn cần theo dõi SLO và incident trong vận hành bình thường.

## 15. Quyền truy cập và an toàn của các hành động vận hành

Hiển thị trạng thái và cho phép thay đổi trạng thái là hai quyền khác nhau. Nhiều người có thể xem pipeline và health, nhưng chỉ một số vai trò được retry job, approve release, reconcile, suspend controller hoặc rollback production.

Các nguyên tắc:

- Áp dụng authorization ở phía máy chủ cho mọi hành động.
- Gắn hành động với service, environment, release ID và revision cụ thể.
- Yêu cầu approval cho hành động rủi ro cao theo policy.
- Ghi audit người thực hiện, lý do, thời điểm và kết quả.
- Hiển thị preview hoặc diff trước khi reconcile hoặc rollback khi phù hợp.
- Tránh để người dùng có thể sửa trực tiếp trạng thái tổng hợp trong catalog.
- Không tiết lộ secret hoặc log chứa dữ liệu nhạy cảm trong portal.

Ví dụ, quyền xem health không đồng nghĩa quyền rollback. Quyền retry pipeline không đồng nghĩa quyền sửa desired state. Nếu người dùng có quyền reconcile, cần nêu rõ controller sẽ áp dụng revision nào và tài nguyên nào có thể thay đổi.

## 16. Theo dõi lịch sử phát hành và quan hệ nguyên nhân

Lịch sử giúp trả lời bản phát hành nào đã thay đổi môi trường, pipeline nào tạo artifact và sức khỏe ứng dụng thay đổi ra sao sau rollout. IDP nên lưu release timeline hoặc liên kết đến dữ liệu nguồn để người dùng có thể điều tra theo thời gian.

Một timeline có thể gồm:

| Thời điểm | Sự kiện | Trạng thái |
|---|---|---|
| 09:10 | Commit `7d9f2a1c` được build | Pipeline running |
| 09:18 | Test và scan hoàn tất, artifact digest được publish | Pipeline succeeded |
| 09:20 | Release manifest được cập nhật | Desired revision changed |
| 09:22 | Controller bắt đầu reconcile | Sync progressing |
| 09:27 | Rollout đạt replica mong muốn | Sync synced |
| 09:35 | Error rate tăng và latency vượt mục tiêu | Application degraded |
| 09:41 | Nhóm vận hành rollback về digest trước | Release rollback initiated |

Timeline là ví dụ minh họa. Các sự kiện phải giữ source timestamp, received timestamp, release ID và nguồn phát. Không nên suy luận quan hệ nhân quả chỉ từ việc hai sự kiện xảy ra gần nhau; cần liên kết qua artifact, revision, deployment ID và telemetry.

## 17. Đo chất lượng phân phối phần mềm

Ba nhóm trạng thái cũng giúp IDP đo hiệu quả ở các giai đoạn khác nhau. Có thể theo dõi:

| Nhóm | Chỉ số | Ý nghĩa |
|---|---|---|
| Pipeline | Lead time, pipeline duration, success rate, queue time, rerun rate | Hiệu quả build, test và phát hành |
| Sync/deployment | Time to sync, reconciliation failure, rollout duration, drift count | Khả năng đưa desired state vào môi trường |
| Application health | Availability, latency, error rate, SLO attainment, incident rate | Kết quả vận hành sau triển khai |
| Liên kết release | Tỷ lệ release có artifact digest, commit và deployment record đầy đủ | Khả năng truy vết từ source đến runtime |
| Phục hồi | Rollback time, change failure rate, time to restore | Khả năng giảm tác động khi thay đổi gây lỗi |

Không nên dùng pipeline success rate làm đại diện duy nhất cho chất lượng phát hành. Pipeline có thể thành công thường xuyên nhưng nhiều release gây suy giảm runtime. Tương tự, sync duration thấp không có nghĩa ứng dụng đáp ứng SLO. Cần đọc các chỉ số cùng nhau và phân tích theo dịch vụ, môi trường, loại thay đổi và thời gian.

## 18. Ví dụ: một release có pipeline thành công nhưng ứng dụng suy giảm

`orders-api` có pipeline build, test và security scan thành công. Artifact `sha256:abcdef...` được publish và release manifest của production được cập nhật. GitOps controller quan sát revision mới, báo `Synced`, rollout đạt 4/4 replica và tất cả pod đều `Ready`.

Sau vài phút, dashboard cho thấy latency p95 tăng từ 250 ms lên 1,6 giây và error rate vượt ngưỡng. Khi đó:

- Pipeline status vẫn là `Succeeded` vì lần chạy build/deploy đã hoàn tất.
- Sync status vẫn là `Synced` vì môi trường đang khớp manifest.
- Application health là `Degraded` vì dịch vụ không đáp ứng mục tiêu vận hành.

IDP hiển thị ba trạng thái riêng, liên kết release ID với artifact digest và mở đúng dashboard của `orders-api` production. Nhóm vận hành có thể so sánh telemetry trước/sau release, xác định thay đổi liên quan và thực hiện rollback theo quyền. Sau rollback, pipeline hoặc deployment history ghi nhận release mới, sync state quay về revision trước và application health được theo dõi đến khi phục hồi.

Ví dụ này cho thấy một lần triển khai có thể thành công về mặt thực thi và đồng bộ nhưng vẫn không thành công về kết quả vận hành. Giao diện tách biệt giúp người dùng xác định đúng lớp cần điều tra.

## 19. Mẫu thiết kế trạng thái cho trang dịch vụ IDP

Trước khi tích hợp trạng thái của một dịch vụ vào portal, nhóm nền tảng và nhóm ứng dụng có thể dùng mẫu sau:

| Thành phần | Câu hỏi cần xác định |
|---|---|
| Pipeline | Provider, run ID, stage, trạng thái, commit và artifact digest là gì? |
| Desired state | Revision hoặc release manifest nào được chọn cho môi trường? |
| Sync | Controller đã quan sát revision nào; trạng thái reconcile và diff là gì? |
| Rollout | Bao nhiêu resource/replica đã cập nhật và sẵn sàng? |
| Application health | SLI/SLO, readiness, latency, error rate và saturation nào được dùng? |
| Incident | Có incident hoặc alert đang mở liên quan đến release không? |
| Source of truth | Hệ thống nào có thẩm quyền cho từng trạng thái? |
| Freshness | `observedAt`, `receivedAt` và stale threshold là gì? |
| Correlation | Service ID, environment ID, release ID, commit và artifact được liên kết thế nào? |
| UI | Người dùng thấy ba trạng thái riêng và có thể mở nguồn chi tiết không? |
| Actions | Ai được retry, approve, reconcile, suspend hoặc rollback? |
| Audit | Hành động thay đổi có người thực hiện, lý do và kết quả không? |

Hiển thị riêng trạng thái pipeline, đồng bộ và sức khỏe ứng dụng giúp developer portal phản ánh đúng quá trình từ mã nguồn đến môi trường đang chạy. Khi mỗi trạng thái có định nghĩa, nguồn dữ liệu, freshness và liên kết release rõ ràng, lập trình viên biết bước nào đã hoàn tất, môi trường đã nhận cấu hình nào và ứng dụng có đang đáp ứng kỳ vọng vận hành hay không. Điều đó giúp điều tra nhanh hơn và tránh quyết định sai dựa trên một tín hiệu thành công duy nhất.
