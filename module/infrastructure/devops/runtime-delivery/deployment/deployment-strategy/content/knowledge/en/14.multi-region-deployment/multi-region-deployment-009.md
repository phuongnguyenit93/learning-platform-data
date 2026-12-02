# Theo dõi độ lệch phiên bản và xác nhận hội tụ sau triển khai

**Chương: Triển khai đa vùng**

Bài học thuộc dịch vụ `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. Khi triển khai một release trên nhiều region, mỗi region có cluster, workload, gateway, cache và dependency riêng. Việc cập nhật không xảy ra đồng thời tuyệt đối: có region hoàn tất sớm, region khác đang pull image, chờ capacity, gặp lỗi health check hoặc tạm dừng theo lịch phát hành.

Vì vậy, một đợt triển khai đa vùng cần theo dõi hai câu hỏi riêng: **mỗi region đang chạy phiên bản nào so với phiên bản được yêu cầu**, và **toàn bộ hệ thống đã đạt trạng thái hội tụ theo chính sách hay chưa**. Chỉ nhìn trạng thái pipeline hoặc cấu hình GitOps là chưa đủ; cần đối chiếu trạng thái mong muốn với workload, traffic, cấu hình và dữ liệu thực tế ở từng region.

## 1. Độ lệch phiên bản và hội tụ là gì?

**Version drift** là sự khác biệt giữa phiên bản thực tế đang chạy và phiên bản mà chính sách phát hành yêu cầu cho một region hoặc workload.

**Convergence** là trạng thái các region thuộc phạm vi phát hành đã đạt mục tiêu riêng được định nghĩa trong release policy, đồng thời đáp ứng điều kiện sức khỏe, cấu hình, traffic và tương thích dữ liệu.

Ví dụ một release có ba region:

| Region | Phiên bản mong muốn | Phiên bản đang chạy | Trạng thái |
|---|---|---|---|
| ap-southeast-1 | 4.8.2 | 4.8.2 | Đã cập nhật |
| ap-northeast-1 | 4.8.2 | 4.8.1 | Đang triển khai |
| eu-west-1 | 4.8.2 | 4.7.9 | Chưa bắt đầu |

Ở thời điểm này, các region chưa hội tụ. Tuy nhiên, drift chưa chắc là lỗi: nếu lịch rollout quy định ap-southeast-1 là Wave 0, ap-northeast-1 là Wave 1 và eu-west-1 là Wave 2, trạng thái trên có thể là tiến độ dự kiến.

Cần phân biệt:

- **Expected drift:** chênh lệch được cho phép trong thời gian rollout hoặc theo exception đã phê duyệt.
- **Unexpected drift:** region lệch ngoài wave, quá deadline, chạy artifact sai hoặc không đáp ứng policy.
- **Unknown state:** không đủ dữ liệu mới để xác định phiên bản thực tế, ví dụ cluster mất kết nối hoặc telemetry đã cũ.
- **Converged:** tất cả region bắt buộc đã đạt target và mọi gate cần thiết đều được xác minh.

Không nên đánh dấu hội tụ chỉ vì manifest mong muốn đã được cập nhật. Hội tụ phải dựa trên trạng thái quan sát được ở data plane.

## 2. Desired state và observed state theo từng region

Control plane có thể lưu một target release chung, nhưng mỗi region cần có trạng thái quan sát riêng.

| Thành phần | Desired state | Observed state |
|---|---|---|
| Release | Release ID và thứ tự phát hành | Release ID thực tế được workload báo cáo |
| Image | Image digest bất biến | Digest của image đang chạy trên Pod/task |
| Configuration | Config revision hoặc checksum mong muốn | Config revision thực tế đã mount/được ứng dụng nạp |
| Workload | Replica count, rollout strategy và target version | Updated/ready/available replicas và Pod conditions |
| Traffic | Region được phép nhận traffic và weight mục tiêu | Route, target health và traffic thực tế |
| Data | Schema version, replication policy và compatibility range | Schema hiện tại, replication lag và trạng thái migration |
| Health | SLO, readiness và smoke-test requirements | Metrics, probes, synthetic checks và lỗi thực tế |

Một release toàn cục có thể có mục tiêu khác nhau theo wave. Ví dụ region ở Wave 0 có target 4.8.2, trong khi region ở Wave 2 vẫn được phép chạy 4.8.1 cho đến thời điểm bắt đầu. Chính sách cần lưu target theo region hoặc wave, thay vì coi mọi khác biệt tức thời là drift lỗi.

Kubernetes Deployment controller quản lý rollout trong một cluster. Nó không tự điều phối tất cả cluster ở nhiều region. Một lớp orchestration cấp cao, GitOps controller hoặc release manager phải theo dõi từng cluster và tổng hợp kết quả.

## 3. Định danh phiên bản phải đủ chính xác

Không nên chỉ dựa vào tag như `4.8.2` hoặc `latest` để xác nhận một release.

Một bản phát hành nên có các định danh:

- **Release ID:** mã của đợt phát hành xuyên suốt các region.
- **Image digest:** định danh bất biến của image được triển khai.
- **Build ID / commit SHA:** nguồn code tạo artifact.
- **Config revision:** phiên bản cấu hình được áp dụng.
- **Schema version:** phiên bản schema hoặc migration liên quan.
- **Policy revision:** phiên bản release policy và danh sách region/wave.
- **Deployment generation:** generation của tài nguyên điều khiển, nếu nền tảng hỗ trợ.

Hai Pod cùng báo tag `4.8.2` nhưng dùng image digest khác nhau không được xem là cùng một artifact. Tag có thể bị ghi đè nếu registry không bật immutable tag. Khi kiểm tra hội tụ, hãy so sánh digest hoặc release manifest đã được xác thực.

Ví dụ release manifest minh họa:

~~~yaml
release:
  id: catalog-2026-11-30-042
  sequence: 20261130042
  service: catalog-api
  artifact:
    image: registry.example.com/catalog-api@sha256:abc123...
    version: "4.8.2"
    commit: "7f3c91a"
  configRevision: "catalog-config-118"
  schemaCompatibility:
    minimum: "v12"
    maximum: "v13"
regions:
  - name: ap-southeast-1
    wave: 0
    required: true
  - name: ap-northeast-1
    wave: 1
    required: true
  - name: eu-west-1
    wave: 2
    required: true
~~~

Đây là cấu trúc minh họa cho release orchestrator, không phải manifest Kubernetes chuẩn. Release ID và sequence giúp so sánh thứ tự phát hành; không nên lấy phép trừ trực tiếp giữa chuỗi semantic version để tính số release bị tụt.

## 4. Các loại drift thường gặp

| Loại drift | Ví dụ | Nguyên nhân có thể |
|---|---|---|
| Artifact drift | Một số Pod chạy image digest cũ | Pull lỗi, rollout chưa xong, tag bị thay đổi |
| Config drift | Image đúng nhưng config checksum khác | ConfigMap/Secret chưa đồng bộ, cache cấu hình cũ |
| Workload drift | Replica hoặc Pod template không khớp | Autoscaling, quota, node capacity hoặc manual change |
| Traffic drift | Route vẫn gửi request đến region/version cũ | Gateway propagation chậm, target group chưa cập nhật |
| Data/schema drift | Region dùng schema hoặc migration khác | Migration chạy lệch thứ tự, replication lag |
| Policy drift | Region không theo wave/target đã duyệt | Exception cũ, policy revision chưa cập nhật |
| Health drift | Version đúng nhưng Pod hoặc dependency không khỏe | Lỗi ứng dụng, thiếu tài nguyên hoặc dependency lỗi |
| Telemetry drift | Không nhận được trạng thái mới từ một region | Agent mất kết nối, scrape lỗi hoặc cluster unreachable |

Một region có image đúng nhưng config sai vẫn chưa hội tụ. Tương tự, Pod Ready không chứng minh traffic đã được route đúng hoặc dữ liệu đã đồng bộ đủ để failover.

Khi điều tra, nên phân loại drift trước khi sửa. Không tự động ép mọi region về cùng phiên bản nếu khác biệt đó đang được policy cho phép hoặc cần thiết để rollback.

## 5. Mô hình trạng thái rollout đa vùng

Một release manager có thể sử dụng các trạng thái sau:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Planned | Release và wave đã được phê duyệt | Kiểm tra artifact, policy và compatibility |
| Preparing | Đồng bộ config, secret và prerequisite | Xác minh dependency và capacity |
| Deploying | Đang triển khai một hoặc nhiều region | Theo dõi workload và rollout status |
| Verifying | Workload mới đã lên, đang kiểm tra traffic/health/data | Chạy smoke test và kiểm tra metrics |
| Converged | Mọi region bắt buộc đạt target và gate | Đóng release hoặc chuyển sang hậu kiểm |
| Degraded | Có region không khỏe hoặc vượt ngưỡng | Dừng wave tiếp theo, điều tra |
| Blocked | Thiếu prerequisite hoặc cần phê duyệt | Giữ trạng thái, không mở rộng |
| Unknown | Không đủ dữ liệu mới để xác nhận | Khôi phục telemetry hoặc truy vấn trực tiếp |
| RollingBack | Đang đưa region về stable release | Xác minh từng region |
| RolledBack | Stable target đã được phục hồi theo policy | Ghi nhận kết quả và kết thúc release |

Sơ đồ luồng tổng quát:

~~~mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> Preparing
    Preparing --> Deploying
    Deploying --> Verifying
    Verifying --> Deploying: Còn region/wave
    Verifying --> Converged: Tất cả region đạt
    Preparing --> Blocked: Thiếu prerequisite
    Deploying --> Degraded: Rollout/health lỗi
    Verifying --> Degraded: Traffic/data gate lỗi
    Degraded --> Deploying: Đã khắc phục và được tiếp tục
    Degraded --> RollingBack: Quyết định rollback
    Deploying --> Unknown: Mất telemetry hoặc cluster
    Verifying --> Unknown: Không xác minh được trạng thái
    Unknown --> Verifying: Đã khôi phục quan sát
    RollingBack --> RolledBack: Stable được xác minh
    Converged --> [*]
    RolledBack --> [*]
~~~

Trạng thái toàn cục nên được tổng hợp từ trạng thái từng region. Một region ở trạng thái Unknown không thể được tính là Converged chỉ vì lần báo cáo cuối cùng của nó từng là Healthy.

## 6. Xác định tiêu chí hội tụ

Trước khi rollout, cần định nghĩa điều kiện nào phải đạt để một region được coi là converged. Một bộ tiêu chí thường gồm:

1. **Artifact:** tất cả replica cần phục vụ đã chạy đúng image digest hoặc target release được policy cho phép.
2. **Workload:** số replica updated/ready/available đạt mục tiêu; không còn Pod cũ ngoài cửa sổ cho phép.
3. **Configuration:** config revision, secret reference và runtime configuration khớp policy.
4. **Health:** readiness, startup, liveness và smoke test đạt.
5. **Traffic:** gateway/load balancer route đúng backend; error rate và latency trong ngưỡng.
6. **Data:** schema tương thích, replication lag dưới ngưỡng và migration ở trạng thái an toàn.
7. **Security:** artifact đã xác thực, policy và secret/certificate còn hiệu lực.
8. **Freshness:** dữ liệu quan sát đủ mới để chứng minh trạng thái hiện tại.

Một region chỉ được đánh dấu Converged khi các gate bắt buộc đều đạt. Nếu workload đã đúng version nhưng metrics provider mất kết nối, trạng thái nên là Unknown hoặc Verifying thay vì Converged.

Ví dụ bảng gate:

| Gate | Điều kiện minh họa | Bằng chứng |
|---|---|---|
| Artifact | Image digest bằng target digest | Pod spec và runtime imageID |
| Workload | Updated replicas = desired replicas; available replicas đạt mục tiêu | Deployment/ReplicaSet status |
| Health | Không có readiness failure kéo dài; smoke test pass | Probe, events và synthetic check |
| Traffic | Route đến target; không có backend cũ ngoài drain window | Gateway config và access metrics |
| Data | Replication lag dưới ngưỡng; schema nằm trong compatibility range | DB/replication telemetry |
| Config | Config revision đúng | Config checksum hoặc application-reported revision |
| Telemetry | Quan sát mới hơn freshness threshold | Timestamp của metric/heartbeat |

Ngưỡng cụ thể phải dựa trên SLO và đặc tính ứng dụng. Không dùng một bộ ngưỡng cố định cho mọi region.

## 7. Theo dõi rollout theo wave

Wave rollout giúp kiểm soát blast radius và phát hiện vấn đề trước khi lan rộng.

Ví dụ:

| Wave | Region | Tỷ lệ/phạm vi | Điều kiện mở wave tiếp |
|---|---|---|---|
| 0 | ap-southeast-1 | Internal hoặc traffic nhỏ | Health, smoke test, data và metrics đạt |
| 1 | ap-northeast-1 | Một region đại diện khác | Wave 0 ổn định trong cửa sổ quan sát |
| 2 | eu-west-1 | Mở rộng region còn lại | Wave 1 đạt và capacity toàn hệ thống đủ |
| Final | Tất cả region bắt buộc | Hoàn tất target | Mọi region converged hoặc exception hợp lệ |

Thứ tự wave cần phản ánh:

- Region có traffic và mức rủi ro khác nhau.
- Data residency và vị trí dữ liệu.
- Khả năng phục hồi nếu region đầu tiên gặp lỗi.
- Khác biệt về dependency, capacity hoặc network.
- Các region có thể failover sang nhau.

Không nhất thiết luôn triển khai region có traffic nhỏ nhất trước. Một region đại diện cho kiến trúc hoặc dependency phức tạp có thể phù hợp hơn để làm wave đầu nếu có blast radius được kiểm soát.

Giữa các wave, cần có thời gian quan sát đủ để phát hiện lỗi chậm như memory leak, queue lag, cache warm-up hoặc replication delay. Không mở wave tiếp theo chỉ vì lệnh deploy ở wave trước trả về thành công.

## 8. Đo độ lệch phiên bản và thời gian drift

Để đo drift, cần một thứ tự release có thể so sánh. Dùng release sequence do pipeline cấp hoặc release metadata đã được sắp thứ tự, không so sánh chuỗi version tùy tiện.

Một số chỉ số:

**Version drift ratio theo region**

~~~text
Drift ratio =
Số replica Ready không chạy target release
------------------------------------------- × 100%
Tổng replica Ready thuộc workload
~~~

Trong giai đoạn rollout có chủ đích, drift ratio có thể khác 0. Chỉ đánh giá là lỗi khi vượt giới hạn của wave hoặc quá deadline.

**Region version skew**

~~~text
Version skew =
Release sequence cao nhất đang chạy
- Release sequence thấp nhất đang chạy
~~~

Chỉ số này hữu ích khi các region thuộc cùng release line và có thứ tự sequence rõ ràng. Không dùng nó thay cho compatibility check.

**Drift age**

~~~text
Drift age = Thời điểm hiện tại - thời điểm bắt đầu drift
~~~

Drift age giúp phát hiện region bị bỏ quên dù drift ratio nhỏ.

**Convergence coverage**

~~~text
Convergence coverage =
Số region bắt buộc đã Converged
-------------------------------- × 100%
Tổng số region bắt buộc
~~~

Region có exception hợp lệ vẫn cần được thể hiện riêng. Không giảm mẫu số âm thầm để làm coverage đạt 100%.

Ví dụ:

| Region | Target sequence | Observed sequence | Drift age | Kết quả |
|---|---:|---:|---:|---|
| ap-southeast-1 | 42 | 42 | 0 phút | Converged |
| ap-northeast-1 | 42 | 41 | 18 phút | In progress |
| eu-west-1 | 42 | 39 | 95 phút | Quá deadline |
| us-east-1 | 42 | Unknown | 12 phút từ heartbeat cuối | Unknown |

Trong ví dụ này, không thể kết luận toàn hệ thống đã hội tụ. Region eu-west-1 cần điều tra; us-east-1 cần khôi phục telemetry hoặc truy vấn trạng thái trực tiếp.

## 9. Thu thập telemetry theo region và release

Mỗi metric, log hoặc trace phục vụ kiểm chứng nên mang các định danh có kiểm soát:

- `region` và `cluster`.
- `service_name` và `namespace`.
- `release_id`, `release_sequence` và `service_version`.
- `image_digest` hoặc artifact identity.
- `config_revision`.
- `wave` và `rollout_phase`.
- `traffic_type` nếu có user, synthetic hoặc shadow.

Không đưa Pod UID, request ID, user ID hoặc trace ID vào label metrics có cardinality cao. Các giá trị này phù hợp hơn với logs/traces.

Ví dụ metrics minh họa:

| Metric | Labels | Ý nghĩa |
|---|---|---|
| `service_release_info` | region, cluster, release_id, image_digest | Phiên bản được báo cáo bởi workload |
| `service_desired_replicas` | region, service | Số replica mục tiêu |
| `service_ready_replicas` | region, service, release_id | Replica Ready theo release |
| `service_available_replicas` | region, service, release_id | Replica Available theo release |
| `service_release_observed_timestamp_seconds` | region, service | Thời điểm telemetry gần nhất |
| `service_config_revision_info` | region, service, config_revision | Revision cấu hình đang được nạp |
| `service_replication_lag_seconds` | region, datastore | Độ trễ sao chép dữ liệu |
| `service_region_route_requests_total` | region, release_id, route | Request được xử lý theo release |

Tên metric trên là ví dụ. Cần chuẩn hóa instrumentation và kiểm tra nguồn phát metric trước khi tạo dashboard.

### 9.1. PromQL minh họa

Số replica Ready theo region và release:

~~~promql
sum by (region, release_id) (
  service_ready_replicas{service="catalog-api"}
)
~~~

Số replica Available so với desired:

~~~promql
sum by (region) (
  service_available_replicas{service="catalog-api"}
)
/
sum by (region) (
  service_desired_replicas{service="catalog-api"}
)
~~~

Tuổi của telemetry gần nhất theo region:

~~~promql
time() -
max by (region) (
  service_release_observed_timestamp_seconds{
    service="catalog-api"
  }
)
~~~

Request rate theo region và release:

~~~promql
sum by (region, release_id) (
  rate(service_region_route_requests_total{
    service="catalog-api",
    traffic_type="user"
  }[5m])
)
~~~

Replication lag theo region:

~~~promql
max by (region) (
  service_replication_lag_seconds{
    datastore="catalog-db"
  }
)
~~~

Các truy vấn là ví dụ theo metric custom; thay tên và label theo hệ thống thực tế. Nếu metric không có sample mới, Prometheus có thể trả dữ liệu stale hoặc không có series; dashboard phải thể hiện rõ Unknown thay vì coi giá trị thiếu là 0.

### 9.2. Log và trace

Access log và trace nên ghi release ID, region, cluster, image version và config revision. Khi điều tra một lỗi chỉ xảy ra ở một region:

1. Tìm request lỗi theo trace ID.
2. Xác định region và gateway đã chọn.
3. Kiểm tra version và config revision của backend.
4. Đối chiếu với release manifest và wave.
5. Kiểm tra dependency, database replica và cache tại region đó.
6. So sánh với region đang khỏe mạnh để tìm khác biệt.

Không dựa vào tên Pod để xác định release lâu dài vì Pod có thể bị thay thế. Dùng release metadata và image digest.

## 10. Xác minh trạng thái Kubernetes ở nhiều cluster

Mỗi Kubernetes cluster cần được truy vấn bằng context tương ứng. Các lệnh ví dụ:

~~~bash
kubectl --context=prod-ap-southeast-1   rollout status deployment/catalog-api -n production --timeout=10m

kubectl --context=prod-ap-southeast-1   get deployment catalog-api -n production -o wide

kubectl --context=prod-ap-southeast-1   get pods -n production -l app=catalog-api   -L version,release-id

kubectl --context=prod-ap-southeast-1   get events -n production --sort-by=.lastTimestamp
~~~

Lặp lại cho từng context region. Có thể dùng script hoặc release orchestrator để tổng hợp kết quả, nhưng phải ghi rõ context/cluster cho mỗi dòng output.

Cần kiểm tra:

- Deployment generation và observedGeneration.
- Desired, updated, ready và available replicas.
- Image spec và runtime imageID.
- Pod conditions, restart count và events.
- ConfigMap/Secret revision hoặc checksum được ứng dụng báo cáo.
- Service selector, EndpointSlice và target health.
- Rollout status và thời điểm hoàn tất.

Kubernetes API ở từng cluster chỉ cho biết trạng thái của cluster đó. Việc tổng hợp nhiều region và xác nhận hội tụ là trách nhiệm của lớp điều phối cấp cao.

## 11. Data compatibility và replication lag giữa các region

Một hệ thống có thể chạy đúng image ở mọi region nhưng vẫn chưa an toàn nếu schema hoặc dữ liệu không tương thích.

Cần phân biệt:

- **Schema version:** cấu trúc dữ liệu đã được migration.
- **Replication state:** dữ liệu đã được sao chép đến region khác tới đâu.
- **Application compatibility:** code version nào đọc/ghi được schema và record format nào.
- **Event compatibility:** producer/consumer ở các region có hiểu message format của nhau không.

Với active-active database, thay đổi schema cần tương thích với các writer đang hoạt động ở nhiều region. Nếu một region đã ghi field hoặc format mới mà region cũ không hiểu, failover có thể làm lỗi request hoặc mất khả năng xử lý dữ liệu.

Một quy trình an toàn thường dùng Expand–Migrate–Contract:

1. Expand schema theo hướng tương thích với phiên bản cũ.
2. Xác minh migration và replication ở các region.
3. Triển khai application mới theo wave.
4. Theo dõi đọc/ghi và event compatibility.
5. Chuyển toàn bộ workload sang code mới.
6. Chỉ contract schema khi không còn region hoặc consumer cũ phụ thuộc.

Không coi replication lag bằng 0 là điều kiện duy nhất. Một số hệ thống có replication bất đồng bộ và chấp nhận lag trong giới hạn. Cần đặt ngưỡng theo RPO/RTO, loại dữ liệu và yêu cầu nghiệp vụ.

## 12. Failover khi các region đang chạy lệch phiên bản

Failover trong lúc rollout là tình huống cần được diễn tập. Region dự phòng có thể đang ở phiên bản cũ theo wave policy, nhưng vẫn phải đủ tương thích để nhận traffic.

Trước khi chuyển traffic sang region khác, xác minh:

- Region đích có đủ capacity để nhận tải tăng.
- Version và config có tương thích với request/client hiện tại.
- Schema và message format mà region đích đọc được tương thích với dữ liệu đã ghi.
- Replication lag đáp ứng RPO.
- Secret, certificate, DNS, network policy và dependency đã sẵn sàng.
- Health check và synthetic transaction đạt.
- Route và failback policy đã rõ.

Nếu region đích chạy version cũ, cần kiểm tra compatibility matrix. Không failover chỉ dựa vào việc endpoint còn sống.

| Region nguồn | Region đích | Kiểm tra trước failover |
|---|---|---|
| 4.8.2 | 4.8.2 | Config, data lag, capacity và route |
| 4.8.2 | 4.8.1 | Backward compatibility với dữ liệu mới và API contract |
| 4.8.2 | 4.7.9 | Chỉ chấp nhận nếu support policy và schema compatibility cho phép |
| Unknown | 4.8.2 | Xác minh data freshness, replication và trạng thái nguồn trước quyết định |

Một release có thể yêu cầu nâng region dự phòng trước khi mở rộng traffic region chính. Điều này làm giảm rủi ro failover sang một version không tương thích.

## 13. Rollback đa vùng

Rollback không nhất thiết là một lệnh toàn cục. Có thể cần rollback một region, một wave hoặc toàn bộ release tùy phạm vi lỗi.

Một quy trình:

1. Dừng mở rộng sang wave tiếp theo.
2. Xác định region bị lỗi và phạm vi traffic chịu ảnh hưởng.
3. Kiểm tra stable release, image digest và config revision còn khả dụng.
4. Xác minh stable version đọc được dữ liệu/schema hiện tại.
5. Chuyển traffic hoặc rollback workload ở region bị ảnh hưởng.
6. Kiểm tra health, route, metrics và replication.
7. Quyết định giữ các region khỏe mạnh ở version mới hay rollback đồng bộ theo policy.
8. Cập nhật desired state và checkpoint để tránh controller tự triển khai lại version lỗi.
9. Xác nhận toàn bộ region trở về trạng thái policy hợp lệ.

Nếu rollback chỉ một region, cần kiểm tra version skew còn lại có nằm trong compatibility window không. Nếu dữ liệu đã được ghi theo format mới không tương thích, rollback code có thể không an toàn; có thể cần roll-forward hoặc migration phục hồi riêng.

Không xóa image, manifest hoặc release metadata cũ trước khi kết thúc rollback window và artifact retention.

## 14. Runbook xác nhận hội tụ sau triển khai

**Bước 1 – Chốt target release**

- Ghi release ID, sequence, image digest, config revision và schema compatibility.
- Liệt kê region bắt buộc và wave.
- Ghi rõ exception hoặc region được phép trì hoãn.
- Xác định convergence gates và freshness threshold.

**Bước 2 – Thu thập trạng thái từng region**

- Đọc workload status và runtime image digest.
- Đọc config revision.
- Đọc route, target health và request share.
- Đọc schema version và replication lag.
- Ghi timestamp của từng nguồn telemetry.

**Bước 3 – Phân loại drift**

- Expected drift trong wave hiện tại.
- Unexpected drift do rollout lỗi hoặc cấu hình lệch.
- Data/config/traffic drift.
- Unknown do telemetry stale hoặc region unreachable.

**Bước 4 – Đánh giá gate**

- Artifact đúng.
- Workload Ready/Available.
- Smoke test và SLO đạt.
- Traffic route đúng.
- Data/schema compatibility đạt.
- Telemetry đủ mới.
- Exception còn hiệu lực và đúng scope.

**Bước 5 – Mở wave tiếp theo hoặc xử lý lỗi**

- Chỉ mở wave mới khi wave trước đạt tiêu chí.
- Giữ rollout nếu còn drift chưa giải thích được.
- Dừng hoặc rollback khi guardrail thất bại.
- Không đánh dấu Converged khi region bắt buộc ở trạng thái Unknown.

**Bước 6 – Đóng release**

- Xác nhận coverage region bắt buộc.
- Lưu snapshot trạng thái cuối theo release ID.
- Ghi exception còn hiệu lực và expiry.
- Giữ artifact và stable revision trong rollback window.
- Phát hành báo cáo kết quả và các drift còn lại đã được chấp thuận.

## 15. Bài thực hành: theo dõi ba region và xác nhận hội tụ

Thực hiện trong lab hoặc staging với ba cluster/region mô phỏng, cùng một service và một release ID.

**Bước 1 – Chuẩn bị baseline**

- Ghi version, image digest, config revision và replica count ở từng region.
- Xác định release sequence và wave.
- Tạo dashboard theo region, version và release ID.
- Đặt ngưỡng freshness và replication lag.

**Bước 2 – Triển khai theo wave**

- Deploy region đầu tiên.
- Chờ workload, health và smoke test đạt.
- Chuyển sang region thứ hai và thứ ba theo policy.
- Ghi timestamp bắt đầu/kết thúc cho từng wave.

**Bước 3 – Tạo drift có kiểm soát**

- Giữ một Pod ở image cũ trong môi trường lab hoặc làm một region chậm rollout.
- Tạo config revision lệch ở một region.
- Làm telemetry của một region stale trong thời gian thử nghiệm.
- Quan sát hệ thống phân loại Expected, Unexpected và Unknown.

**Bước 4 – Kiểm tra convergence gates**

- So sánh image digest và config revision.
- Kiểm tra updated/ready/available replicas.
- Kiểm tra route và traffic thực tế.
- Kiểm tra schema compatibility và replication lag.
- Xác nhận region stale không được tính Converged.

**Bước 5 – Thử failover và rollback**

- Mô phỏng region chính mất khả năng phục vụ.
- Kiểm tra compatibility của region đích đang ở version khác.
- Chuyển traffic trong lab.
- Rollback một region hoặc một wave.
- Xác nhận release controller không tự áp lại version đã bị rollback.

**Bước 6 – Kết thúc**

- Đưa các region về target hoặc trạng thái exception được phê duyệt.
- Xác minh convergence coverage.
- Lưu report và bằng chứng theo release ID.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Release | Release ID, sequence, image digest và config revision |
| Region / wave | Region, cluster, wave và target |
| Observed version | Version, digest và số replica theo version |
| Drift | Loại, tỷ lệ, thời gian tồn tại và nguyên nhân |
| Freshness | Timestamp cuối của telemetry từng region |
| Workload | Desired, updated, ready và available replicas |
| Traffic | Route, target health và observed request share |
| Data | Schema version, replication lag và compatibility |
| Failover | Region nguồn/đích, version và kết quả |
| Rollback | Scope, stable target, thời gian và xác minh |
| Convergence | Số region đạt / tổng region bắt buộc |
| Kết luận | Converged / Degraded / Blocked / Unknown và lý do |

## 16. Tiêu chí hoàn thành

Một đợt triển khai đa vùng được xác nhận hội tụ khi nhóm vận hành chứng minh được:

- Release ID, release sequence, image digest và config revision được xác định rõ.
- Mỗi region có desired state và observed state riêng.
- Expected drift được phân biệt với unexpected drift và Unknown.
- Wave rollout chỉ tiến khi region trước đạt gate đã định.
- Workload, artifact, config và traffic ở từng region khớp policy.
- Health check, smoke test và SLO đạt yêu cầu.
- Schema, event và dữ liệu tương thích trong giai đoạn nhiều version cùng tồn tại.
- Replication lag và failover readiness nằm trong ngưỡng.
- Telemetry đủ mới; region mất quan sát không được tính là Converged.
- Rollback có thể thực hiện theo region/wave và không bị controller tự ghi đè.
- Báo cáo cuối có convergence coverage, drift age, exception và bằng chứng theo release ID.

Triển khai đa vùng không đòi hỏi mọi region đổi phiên bản trong cùng một thời điểm. Nó đòi hỏi mỗi khác biệt phải có lý do, thời hạn và giới hạn tương thích rõ ràng. Khi desired state, observed state và telemetry được theo dõi theo region, nhóm vận hành có thể phân biệt tiến độ bình thường với drift bất thường, xác nhận hội tụ bằng bằng chứng và xử lý failover hoặc rollback an toàn.
