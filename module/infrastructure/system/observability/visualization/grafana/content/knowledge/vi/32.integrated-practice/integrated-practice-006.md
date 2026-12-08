# Biểu diễn các đợt triển khai cùng trạng thái dịch vụ

> **Chương:** Thực hành tổng hợp  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Phạm vi:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một nhóm SRE triển khai phiên bản `checkout-api 2.8.0` theo từng đợt: staging, canary ở một cụm production, sau đó mở rộng sang các cụm còn lại. Trong thời gian đó, dashboard vận hành phải trả lời đồng thời ba câu hỏi: **đợt triển khai diễn ra lúc nào và ở đâu; trạng thái từng dịch vụ thay đổi ra sao; thay đổi về sức khỏe có trùng với rollout hay không?**

Nếu chỉ xem deployment history, người trực ca biết phiên bản nào đã phát hành nhưng không biết dịch vụ có suy giảm. Nếu chỉ xem biểu đồ error rate, họ thấy lỗi tăng nhưng khó xác định thay đổi nào vừa xảy ra. Nếu chỉ dùng annotation trên một biểu đồ tổng, các lần triển khai ở nhiều service/cluster có thể chồng lên nhau và che khuất quan hệ thời gian.

Bài này hướng dẫn xây dựng **dashboard tích hợp sự kiện triển khai và trạng thái dịch vụ**. Ta chuẩn hóa event schema, đưa deployment events vào Grafana annotations, biểu diễn trạng thái bằng State timeline hoặc Status history, thêm các panel metrics/Logs/Traces, và tạo đường drill-down từ mốc triển khai tới bằng chứng vận hành. Phần thực hành dùng dữ liệu canary/lab để kiểm tra rollout thành công, rollout lỗi, rollback, partial rollout và trường hợp không có telemetry.

**Kết quả học tập:** thiết kế deployment event record; phân biệt deployment lifecycle với service health; chọn annotation point hay time region; tạo query annotation từ event store hoặc Loki; xây dựng status series có value mapping; chồng mốc triển khai lên time-series panels; đối chiếu cửa sổ trước/sau deploy; liên kết logs/traces/change record; kiểm tra nhiều service và nhiều cluster; và nghiệm thu dashboard bằng kịch bản vận hành.

## 1. Mô hình vận hành: event triển khai và trạng thái dịch vụ là hai luồng khác nhau

Một lần deploy là **sự kiện thay đổi**. Trạng thái dịch vụ là **quan sát theo thời gian**. Chúng liên quan nhưng không thể thay thế nhau.

| Luồng | Câu hỏi | Ví dụ |
|---|---|---|
| Deployment events | Điều gì được thay đổi, ở đâu, khi nào? | Checkout v2.8.0 bắt đầu canary lúc 10:05 UTC |
| Service health | Dịch vụ hoạt động ra sao trong từng khoảng thời gian? | Healthy → Degraded → Healthy |
| Metrics | Tín hiệu định lượng thay đổi thế nào? | Error ratio tăng, p95 latency tăng |
| Logs | Lỗi cụ thể nào xuất hiện? | Migration timeout, connection refused |
| Traces | Request nào chậm/hỏng và span nào gây ra? | Checkout gọi inventory vượt timeout |
| Alert events | Khi nào hệ thống phát hiện điều kiện bất thường? | HighErrorRate firing/resolved |

Dashboard tốt đặt các luồng này trên cùng một trục thời gian và cùng scope service/environment. Nó không tự kết luận deployment là nguyên nhân; nó giúp người vận hành kiểm tra tương quan và truy cập bằng chứng.

### Ví dụ chuỗi sự kiện

~~~text
10:00  Checkout v2.7.9 đang Healthy
10:05  Deploy v2.8.0 bắt đầu ở canary cluster
10:07  Error ratio tăng từ 0,2% lên 4,8%
10:08  Service health chuyển Healthy → Degraded
10:10  Alert HighErrorRate firing
10:13  Rollout dừng, rollback v2.7.9 bắt đầu
10:17  Error ratio giảm
10:19  Service health trở lại Healthy
10:22  Alert resolved
~~~

Trên dashboard, người trực ca nhìn thấy deployment region từ 10:05–10:13, trạng thái dịch vụ, error ratio, alert transition và links tới logs/traces. Tương quan thời gian là manh mối điều tra, không phải bằng chứng nhân quả tuyệt đối.

## 2. Xác định câu hỏi và người dùng của dashboard

Trước khi chọn panel, viết rõ các câu hỏi mà dashboard phải trả lời:

1. Những deployment nào đã bắt đầu/kết thúc trong time range?
2. Deployment thuộc service, environment, cluster và namespace nào?
3. Phiên bản cũ/mới và kết quả rollout là gì?
4. Trạng thái dịch vụ trước, trong và sau rollout thay đổi ra sao?
5. Error rate, latency, traffic và saturation có biến động bất thường không?
6. Có alert firing/resolved trùng khoảng thời gian đó không?
7. Có thể mở logs/traces và CI/CD change record từ một event không?
8. Một rollout có thành công ở tất cả clusters hay chỉ một phần?
9. Dữ liệu trạng thái không có nghĩa là Healthy hay Unknown?
10. Dashboard có phân biệt được một deployment event với một service outage không?

### Ba góc nhìn

| Người dùng | Điều họ cần | Panel ưu tiên |
|---|---|---|
| On-call/SRE | Phát hiện tác động, so sánh trước/sau, drill-down | Status timeline, error ratio, latency, deployment annotations |
| Release engineer | Tiến độ rollout theo cluster/service/version | Deployment table, rollout timeline, success/failure |
| Service owner | Sức khỏe và lịch sử thay đổi của service | Service status, RED metrics, logs/traces links |

Dashboard tổng hợp không nên biến thành một màn hình chứa tất cả raw logs và traces. Overview cần cho thấy trạng thái và thời điểm; trang detail xử lý dữ liệu điều tra sâu.

## 3. Chuẩn hóa deployment event schema

Deployment events cần có định danh ổn định và thời gian rõ ràng. Một schema tối thiểu:

| Field | Kiểu | Ví dụ | Mục đích |
|---|---|---|---|
| `event_id` | string | `dep-20261208-0042` | ID duy nhất của event |
| `event_type` | string | `deployment` | Phân loại event |
| `started_at` | timestamp UTC | `2026-12-08T10:05:00Z` | Bắt đầu rollout |
| `finished_at` | timestamp UTC/null | `2026-12-08T10:13:00Z` | Kết thúc/đóng region |
| `environment` | string | `production` | Môi trường |
| `cluster` | string | `prod-hcm-01` | Cluster |
| `namespace` | string | `checkout` | Namespace workload |
| `service_name` | string | `checkout-api` | Service bị thay đổi |
| `version_from` | string | `2.7.9` | Phiên bản trước |
| `version_to` | string | `2.8.0` | Phiên bản mới |
| `rollout_stage` | string | `canary` | canary, progressive, full |
| `result` | enum | `succeeded` | started/running/promoted/succeeded/failed/rolled_back |
| `deploy_id` | string | `release-0042` | Định danh rollout |
| `change_url` | URL | Link CI/CD nội bộ | Mở change record |
| `commit_sha` | string | `a1b2c3d4` | Truy vết source |
| `actor` | string | `release-bot` | Tác nhân đã deploy |

Đây là schema đề xuất cho lab, không phải schema bắt buộc của Grafana. Chuẩn hóa field names, timestamp và enum giữa các hệ thống CI/CD trước khi tạo annotation query.

### Event point và rollout region

- Dùng **point event** khi chỉ cần đánh dấu một thời điểm: deployment started, approval, rollback triggered.
- Dùng **time region** khi có start/end: canary window, rollout window, maintenance window.
- Một rollout có thể tạo nhiều event points (started, promoted, failed) và một region tổng hợp; không nên gộp mọi lifecycle transition vào một marker không rõ nghĩa.

### Quy ước thời gian

- Lưu event timestamp theo UTC.
- Chuyển đổi về định dạng mà datasource annotation query yêu cầu.
- Không trộn timestamp local không có timezone với UTC.
- Ghi rõ semantics của `finished_at`: kết thúc rollout, không nhất thiết là thời điểm service đã ổn định.
- Nếu event chưa kết thúc, để `finished_at` null; không tự điền thời điểm hiện tại vào lịch sử lưu trữ.

## 4. Chọn nguồn dữ liệu cho deployment events

Có ba cách phổ biến:

| Nguồn | Ưu điểm | Giới hạn/cần kiểm soát |
|---|---|---|
| Event store/SQL | Có schema, lọc theo service/cluster, timestamp và link rõ | Cần quản trị database và quyền truy cập |
| Loki deployment logs | Có thể tái sử dụng log pipeline, labels environment/service | Log parsing, retention và query limits; không biến mọi field thành stream label |
| Grafana annotations API/UI | Ghi marker trực tiếp vào Grafana | Cần tích hợp producer, quyền ghi và lifecycle quản lý annotations |

### Khuyến nghị chọn nguồn

- Nếu CI/CD đã phát event có cấu trúc vào event store, dùng event store làm nguồn lịch sử có thể truy vấn.
- Nếu deployment controller đã phát structured logs vào Loki, dùng LogQL để tìm events và map timestamp/text/tags theo khả năng annotation query của plugin.
- Nếu chỉ cần một marker nhỏ và muốn lưu annotation trong Grafana, dùng annotation API/UI theo API version và auth của deployment.
- Giữ source-of-truth của deployment history ở CI/CD/event store; annotation trong dashboard là lớp hiển thị/correlation.

**Không dùng metric label `deploy_id` hoặc `commit_sha` làm cách lưu lịch sử event lâu dài.** Mỗi lần deploy tạo label value mới có thể làm time-series cardinality tăng. Metrics nên phản ánh trạng thái/đại lượng vận hành có vòng đời rõ; event chi tiết nên ở event store/logs.

## 5. Ví dụ event store và annotation query

Giả sử có bảng PostgreSQL `deployment_events`:

~~~sql
CREATE TABLE deployment_events (
  event_id       text PRIMARY KEY,
  started_at     timestamptz NOT NULL,
  finished_at    timestamptz,
  environment    text NOT NULL,
  cluster        text NOT NULL,
  namespace      text NOT NULL,
  service_name   text NOT NULL,
  version_from   text,
  version_to     text NOT NULL,
  rollout_stage  text NOT NULL,
  result         text NOT NULL,
  deploy_id      text NOT NULL,
  change_url     text,
  commit_sha     text
);
~~~

Một annotation query SQL có thể trả fields tương đương `time`, `timeEnd`, `text`, `tags`:

~~~sql
SELECT
  started_at AS time,
  finished_at AS "timeEnd",
  service_name || ' ' || version_to || ' (' || result || ')' AS text,
  ARRAY[environment, cluster, service_name, result] AS tags
FROM deployment_events
WHERE $__timeFilter(started_at)
  AND environment = '$environment'
  AND cluster IN (${cluster:sqlstring})
  AND service_name IN (${service:sqlstring})
ORDER BY started_at;
~~~

Ví dụ trên minh họa mapping cho PostgreSQL datasource annotation query. Macro và interpolation phải được kiểm tra theo phiên bản Grafana/PostgreSQL plugin; tên cột `timeEnd`, định dạng tags và formatter variable cần khớp hướng dẫn plugin. Query giả định `environment` là single-value; cluster và service có thể là Multi-value qua formatter SQL. Nếu bật Include All, không đặt custom All value là regex `.*` cho biểu thức SQL IN; cấu hình danh sách mở rộng phù hợp hoặc bỏ All trong query này. Không nối input người dùng vào SQL tùy tiện.

### Event point và region từ SQL

- `time` là thời điểm bắt đầu.
- `timeEnd` là thời điểm kết thúc; nếu có thì Grafana có thể hiển thị region.
- `text` là nội dung tooltip.
- `tags` hỗ trợ lọc/nhận diện event theo field.

Không để query trả toàn bộ lịch sử deployments khi dashboard chỉ xem 6 giờ. Dùng time filter, environment/service filters và giới hạn phù hợp.

## 6. Ví dụ deployment event từ Loki

Một structured log từ release controller:

~~~json
{
  "event": "deployment",
  "event_id": "dep-20261208-0042",
  "environment": "production",
  "cluster": "prod-hcm-01",
  "namespace": "checkout",
  "service_name": "checkout-api",
  "version_from": "2.7.9",
  "version_to": "2.8.0",
  "rollout_stage": "canary",
  "result": "started",
  "deploy_id": "release-0042",
  "change_url": "https://ci.example.internal/releases/0042"
}
~~~

Structured log có thể được lưu trong Loki với một số labels ổn định như `job`, `environment`, `cluster`; các thuộc tính chi tiết còn lại để trong log body/structured metadata theo pipeline. Tránh tạo stream label cho `event_id`, `commit_sha`, `deploy_id` hoặc raw user identity nếu chúng có cardinality cao.

Ví dụ LogQL để tìm events:

~~~logql
{job="release-controller", environment=~"${environment:regex}"}
  | json
  | event="deployment"
  | service_name=~"${service:regex}"
~~~

Đây là query tìm structured log; để dùng làm annotation, cấu hình annotation query của Loki datasource theo khả năng phiên bản/plugin, ánh xạ timestamp và nội dung hiển thị. Không giả định một log query bất kỳ tự trở thành annotation nếu chưa cấu hình query trong Dashboard settings → Annotations.

### Những điều cần xác minh

1. Timestamp log là event time hay ingestion time?
2. JSON parser có đọc đúng `service_name`, `version_to`, `result`?
3. Multi-value variable đã nội suy thành regex hợp lệ?
4. Annotation query có trả event time và text như mong muốn?
5. Tags có phản ánh environment/cluster/service/result?
6. Query có giới hạn time range và không quét toàn bộ deployment logs?

## 7. Annotation trong Grafana: điểm, vùng và nội dung

Dashboard annotations hiển thị các sự kiện trên trục thời gian của panel. Annotation có thể được thêm thủ công, tạo từ query datasource hoặc ghi bằng API phù hợp với Grafana deployment.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Time | Thời điểm marker | Deployment started |
| Time end | Kết thúc region (nếu có) | Canary window ended |
| Text | Nội dung tooltip | checkout-api 2.8.0 — canary started |
| Tags | Nhóm/lọc annotation | production, prod-hcm-01, checkout-api |
| Data link | Điều hướng tới change record | CI/CD release URL |

### Tạo annotation query

1. Mở Dashboard settings → Annotations.
2. Chọn Add annotation query.
3. Chọn datasource chứa deployment events.
4. Viết query theo time range hiện tại và variable scope.
5. Cấu hình title/text/tags theo fields mà datasource/plugin hỗ trợ.
6. Chạy Preview/Query Inspector nếu có.
7. Lưu và mở một time range có deployment event để kiểm tra marker.

Tên menu và cách map fields có thể khác theo Grafana version/plugin. Dùng đúng UI/API docs của deployment đang chạy.

### Chọn marker rõ ràng

- Một annotation cho mỗi transition quan trọng, ví dụ `started`, `promoted`, `failed`, `rolled_back`.
- Text nên ngắn, có service, version và result.
- Tags nên có environment/cluster/service để lọc.
- Region thể hiện khoảng rollout nếu có start/end đáng tin cậy.
- Tránh nhồi toàn bộ JSON event vào tooltip.

Annotation không phải trạng thái dịch vụ. Marker `deployment succeeded` chỉ nói pipeline hoàn tất; nó không chứng minh error rate, latency hoặc user experience tốt.

## 8. Thiết kế service health state

Để vẽ State timeline/Status history, cần một chuỗi trạng thái có semantics ổn định. Tránh suy diễn service health từ một metric duy nhất nếu metric đó chỉ đo một thành phần.

### Phân biệt health signals

| Signal | Đo điều gì? | Không chứng minh điều gì? |
|---|---|---|
| `up` | Prometheus scrape target có scrape thành công | User request của service đều thành công |
| `process_start_time_seconds` | Process đã khởi động khi nào | Service đã sẵn sàng phục vụ |
| `service_ready` | Readiness theo instrumentation | End-to-end dependency/SLI hoàn toàn khỏe |
| Error ratio | Tỷ lệ request lỗi trong cửa sổ | Service không có lỗi khi traffic bằng 0 |
| p95 latency | Độ trễ phân vị theo query đã định nghĩa | Mọi request đều nhanh |
| SLO burn rate | Mức tiêu thụ error budget | Nguyên nhân gốc của lỗi |

### Định nghĩa state code cho lab

Chọn một metric gauge `service_health_status` do health evaluator phát:

| Giá trị | State | Ý nghĩa |
|---:|---|---|
| 0 | Down | Health evaluator xác nhận service không phục vụ |
| 1 | Degraded | Service còn phục vụ nhưng vi phạm điều kiện sức khỏe |
| 2 | Healthy | Các điều kiện health đã đạt |
| 3 | Maintenance | Đang trong maintenance được công bố |

**No data/null không phải giá trị 0.** Nếu không có sample, dashboard phải biểu diễn Unknown/No data hoặc một trạng thái riêng; không tự biến mất telemetry thành Down hay Healthy.

### PromQL ví dụ

~~~promql
max by (environment, cluster, service_name) (
  service_health_status{
    environment="$environment",
    cluster=~"${cluster:regex}",
    service_name=~"${service:regex}"
  }
)
~~~

Query giả định metric `service_health_status` có đúng một trạng thái có ý nghĩa cho mỗi service/cluster và timestamp. Nếu có nhiều evaluator/replicas, xác định quy tắc tổng hợp trước; `max` chỉ là ví dụ, không phải phép tổng hợp đúng cho mọi mô hình.

### Nếu chỉ có `up`

~~~promql
min by (environment, cluster, service_name) (
  up{
    environment="$environment",
    cluster=~"${cluster:regex}",
    service_name=~"${service:regex}"
  }
)
~~~

Kết quả 0/1 có thể cho biết có target scrape thất bại trong từng cluster theo phép tổng hợp đã chọn. Đặt tên panel là **Scrape target availability**, không gọi đó là service health toàn diện. Nếu service có nhiều replicas trong một cluster, `min` làm một target down khiến service hiển thị 0; dùng `avg` sẽ biểu diễn tỷ lệ targets up, nhưng vẫn không phải user-facing SLI.

### Định nghĩa state từ SLI

Nếu cần suy ra trạng thái từ error ratio/latency, định nghĩa thresholds cùng cửa sổ đánh giá và điều kiện no traffic. Có thể đưa logic vào recording rule hoặc health evaluator để tái sử dụng. Không gắn trực tiếp màu Healthy/Down vào một số đo chưa được xác định semantics.

## 9. Chọn State timeline hay Status history

Hai panel đều giúp xem state theo thời gian nhưng phục vụ cách đọc khác nhau.

| Visualization | Dùng khi | Cách đọc |
|---|---|---|
| **State timeline** | Muốn thấy các khoảng thời gian và lần chuyển trạng thái | Mỗi series/entity là một row; màu thể hiện state qua thời gian |
| **Status history** | Muốn xem lịch sử các giá trị trạng thái theo từng mốc | Các cell/segments thể hiện state theo thời điểm, phù hợp so sánh nhiều entities |

Tên/chi tiết option có thể thay đổi theo Grafana version. Chọn panel phù hợp với cách dữ liệu được trả về và kiểm tra bằng dashboard lab.

### Cấu hình State timeline

1. Thêm panel, chọn visualization **State timeline**.
2. Chọn Prometheus datasource và query range cho metric state.
3. Đặt Format/Query type để trả time series theo service.
4. Trong Value mappings, map 0 → Down, 1 → Degraded, 2 → Healthy, 3 → Maintenance.
5. Chọn màu nhất quán theo quy ước vận hành.
6. Cấu hình row labels/legend để nhận diện service và cluster.
7. Chọn cách hiển thị null/No value thành Unknown.
8. Kiểm tra merge/consecutive values để tránh marker quá dày.
9. Đặt Min interval phù hợp với chu kỳ health evaluator.
10. So sánh một đoạn có state change thật với nguồn sự kiện gốc.

### Cấu hình Status history

1. Thêm panel **Status history**.
2. Dùng query range trả về một series cho mỗi service hoặc cluster/service.
3. Map các giá trị state về tên dễ đọc.
4. Chọn row name từ labels service/cluster.
5. Giới hạn time range theo mục tiêu dashboard.
6. Hiển thị Unknown cho khoảng thiếu dữ liệu.
7. Kiểm tra panel có phân biệt được Healthy, Degraded, Down và Maintenance.

### Không biến missing sample thành Healthy

Nếu query không có sample trong một khoảng, state đó là **Unknown/No data** cho tới khi có bằng chứng khác. Cần xác định:

- Metric chưa được scrape?
- Service chưa tồn tại trong khoảng đó?
- Exporter bị mất?
- Query selector sai?
- Retention không còn dữ liệu?

Tùy yêu cầu, có thể dùng fill/transform để hiển thị trạng thái Unknown, nhưng không dùng giá trị mặc định 2 (Healthy) cho mọi null.

## 10. Value mappings và màu sắc phải có semantics nhất quán

Đề xuất mapping cho lab:

| Numeric value | Display text | Màu quy ước | Diễn giải |
|---:|---|---|---|
| 0 | Down | Đỏ | Health evaluator xác nhận service không phục vụ |
| 1 | Degraded | Cam | Vẫn phục vụ nhưng có điều kiện vi phạm |
| 2 | Healthy | Xanh lá | Các điều kiện health đã đạt |
| 3 | Maintenance | Xanh dương/xám | Đang bảo trì có kế hoạch |
| Null | Unknown | Xám | Không đủ dữ liệu kết luận |

Đây là quy ước minh họa; đội vận hành cần thống nhất màu và semantics trong tất cả dashboard. Tránh dùng màu đỏ cho deployment failed và service down mà không có label/text rõ ràng; người xem phải biết màu đang biểu thị deployment result hay health state.

### Hai lớp trạng thái riêng

**Deployment lifecycle:**

- Started
- Running/Canary
- Promoted
- Succeeded
- Failed
- Rolled back

**Service health:**

- Healthy
- Degraded
- Down
- Maintenance
- Unknown

Ví dụ deployment có thể succeeded nhưng service chuyển degraded sau vài phút. Dashboard cần thể hiện đồng thời cả hai kết quả.

## 11. Đặt deployment annotations trên các biểu đồ metrics

Grafana dashboard annotations có thể xuất hiện trên time-series panels để đánh dấu sự kiện theo thời gian. Khi đã cấu hình annotation query đúng, người xem có thể so sánh event với các metric như:

- Request rate.
- Error ratio.
- p50/p95/p99 latency.
- Saturation (CPU, memory, queue depth, connection pool).
- SLO burn rate.

### Ví dụ request rate theo service

~~~promql
sum by (environment, cluster, service_name) (
  rate(
    http_requests_total{
      environment="$environment",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
~~~

### Error ratio theo service

~~~promql
100 *
sum by (environment, cluster, service_name) (
  rate(
    http_requests_total{
      environment="$environment",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}",
      status_code=~"5.."
    }[$__rate_interval]
  )
)
/
sum by (environment, cluster, service_name) (
  rate(
    http_requests_total{
      environment="$environment",
      cluster=~"${cluster:regex}",
      service_name=~"${service:regex}"
    }[$__rate_interval]
  )
)
and on (environment, cluster, service_name)
(
  sum by (environment, cluster, service_name) (
    rate(
      http_requests_total{
        environment="$environment",
        cluster=~"${cluster:regex}",
        service_name=~"${service:regex}"
      }[$__rate_interval]
    )
  ) > 0
)
~~~

Nếu metric status label có tên khác, thay bằng label thực tế. Phần điều kiện AND giữ lại service có traffic trong cửa sổ; service không có request không bị hiển thị error ratio bằng 0 như thể đã có dữ liệu. Xác minh hành vi No data/No traffic trong panel.

### p95 latency từ histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le, environment, cluster, service_name) (
    rate(
      http_request_duration_seconds_bucket{
        environment="$environment",
        cluster=~"${cluster:regex}",
        service_name=~"${service:regex}"
      }[$__rate_interval]
    )
  )
)
~~~

Query này giả định histogram classic có bucket label le. Với native histograms hoặc metric schema khác, query phải được điều chỉnh theo instrumentation/backend.

### Đọc deployment marker cùng metrics

1. Chọn time range bao gồm 15 phút trước và ít nhất 30 phút sau rollout.
2. Tìm annotation started và succeeded/failed.
3. Quan sát error ratio, latency và traffic trước marker.
4. So thời điểm state chuyển Degraded/Down với event.
5. Xem alert firing/resolved.
6. Mở logs/traces quanh thời điểm bất thường.
7. Ghi nhận cả thay đổi khác: traffic spike, dependency outage, config change.

Không kết luận deploy gây sự cố chỉ vì marker và metric spike nằm gần nhau. Tìm bằng chứng ở logs/traces, rollout scope, version, dependency và các thay đổi đồng thời.

## 12. Biểu diễn tiến độ rollout theo service và cluster

Khi triển khai nhiều cụm, một trạng thái tổng hợp duy nhất có thể che giấu partial failure. Ví dụ 4/5 clusters đã thành công nhưng một cluster còn chạy phiên bản cũ.

### Deployment table nên có

| Field | Mục đích |
|---|---|
| Environment | Staging/production |
| Cluster | Nơi rollout diễn ra |
| Namespace | Phạm vi workload |
| Service | Dịch vụ được cập nhật |
| Version from → to | Thay đổi phiên bản |
| Stage | Canary/progressive/full |
| Result | Started/succeeded/failed/rolled_back |
| Started/finished | Thời lượng và thứ tự |
| Deploy ID | Định danh đợt triển khai |
| Change URL | Liên kết CI/CD/change record |

### Ví dụ rollout status table

| Cluster | Service | Version | Stage | Result | Health hiện tại |
|---|---|---|---|---|---|
| prod-hcm-01 | checkout-api | 2.8.0 | Full | Succeeded | Healthy |
| prod-hcm-02 | checkout-api | 2.8.0 | Full | Succeeded | Degraded |
| prod-hcm-03 | checkout-api | 2.7.9 | Blocked | Failed | Healthy |
| prod-hcm-01 | payment-api | 4.1.2 | Canary | Running | Healthy |

Dữ liệu giả định. Hãy giữ Deployment result và Service health thành hai cột riêng. Nếu chỉ có một cột Status, người đọc dễ nhầm pipeline succeeded là service healthy.

### Không aggregate mất cluster dimension

Nếu query trạng thái chỉ aggregate theo service, một cluster Healthy có thể che trạng thái Down ở cluster khác. Khi điều tra rollout đa cụm, giữ cluster trong series:

~~~promql
max by (environment, cluster, service_name) (
  service_health_status{
    environment="$environment",
    cluster=~"${cluster:regex}",
    service_name=~"${service:regex}"
  }
)
~~~

Chỉ tổng hợp về service-level khi đã định nghĩa rõ quy tắc: all clusters healthy, quorum healthy, hay tỷ lệ clusters healthy. Không dùng phép max mặc định để tuyên bố toàn bộ service healthy.

## 13. Thiết kế dashboard layout theo luồng điều tra

Một layout tham khảo:

~~~text
┌──────────────────────────────────────────────────────────────┐
│ Variables: Environment | Cluster | Namespace | Service       │
│ Time range | Refresh                                        │
├──────────────────────────────────────────────────────────────┤
│ Deployment summary: Running | Succeeded | Failed | Rollback   │
├──────────────────────────────────────────────────────────────┤
│ Service state timeline (mỗi row = service/cluster)           │
├──────────────────────────────────────────────────────────────┤
│ Request rate + Error ratio + p95 latency                     │
│ Deployment annotations trên cùng trục thời gian              │
├──────────────────────────────────────────────────────────────┤
│ Rollout table: version, stage, result, started, finished      │
├──────────────────────────────────────────────────────────────┤
│ Alerts | Logs | Traces | Change links                         │
└──────────────────────────────────────────────────────────────┘
~~~

### Thứ tự đọc

1. Chọn environment/cluster/service và time range.
2. Xem tổng quan deployment status.
3. Xem State timeline để tìm service chuyển trạng thái.
4. Đối chiếu deployment markers với RED metrics.
5. Xem rollout table để tìm cluster/version khác biệt.
6. Drill-down logs/traces và CI/CD.

### Variables cần thiết

- `environment`: staging/production.
- `cluster`: cluster hoặc All trong phạm vi được phép.
- `namespace`: namespace.
- `service`: service được triển khai.
- `deploy_id`: chỉ nên là variable tùy chọn khi danh sách nhỏ/đã scope; tránh tải toàn bộ deployment IDs.

Không để All mặc định trên mọi biến nếu dashboard có thể tải hàng trăm service và hàng nghìn pods. Dùng chained variables để giảm phạm vi, và giữ query scope ở backend.

## 14. Data links: từ deployment event đến change record

Deployment table nên chứa change URL hoặc một định danh có thể tạo link.

### Cấu hình link

1. Trong Table panel, mở Field overrides cho cột change_url hoặc cột deployment.
2. Thêm Data link.
3. Dùng URL từ field event đã được kiểm soát/allowlisted.
4. Đặt title dễ hiểu như Open release record.
5. Mở link thử với account vận hành có quyền.

Nếu URL được tạo từ biến, dùng formatter/escaping phù hợp và không cho phép user-controlled arbitrary URL. Nếu CI/CD URL cần đăng nhập, người xem vẫn phải có quyền trong CI/CD.

### Link sang dashboard service detail

Data link có thể truyền:

- Environment.
- Cluster.
- Service.
- Time range.
- Deploy ID.

URL cần dùng dashboard UID ổn định và variable names đúng ở dashboard đích. Kiểm tra cả Single/Multi selection, dấu cách, slash và ký tự đặc biệt.

### Link logs và traces

- Từ deployment row, mở Explore Loki với time range quanh event.
- Từ log có trace ID, dùng derived field/data link để mở Tempo.
- Từ metric exemplar, mở trace nếu instrumentation và datasource exemplar mapping hỗ trợ.
- Giữ service/environment/time scope qua đường link.

Không đưa token hoặc credentials vào URL. Link chỉ điều hướng; nó không tự cấp quyền xem Grafana, Loki, Tempo hay CI/CD.

## 15. Alert transitions trong cùng timeline

Deployment event, service health và alert state nên hiển thị như các lớp khác nhau:

| Layer | Ví dụ | Ý nghĩa |
|---|---|---|
| Deployment annotation | Release started | Thay đổi được phát hành |
| Health state | Degraded | Service health evaluator ghi nhận trạng thái |
| Alert transition | HighErrorRate firing | Alert rule thỏa điều kiện |
| Recovery event | Rollback completed | Hành động khôi phục đã hoàn tất |

Một alert có thể firing sau deployment vài phút vì pending period/evaluation interval. Không ép timestamp alert bằng timestamp deploy.

### Kiểm tra alert context

- Rule labels có environment/service/cluster đúng không?
- Annotation/summary có chứa dashboard link hợp lệ?
- Alert history có cùng time zone với deployment event?
- Alert resolved sau rollback hay chỉ hết điều kiện firing?
- Notification có link tới logs/traces hoặc runbook phù hợp?

Alerting có evaluation lifecycle riêng. Dashboard annotation giúp đọc lịch sử; nó không thay thế alert rule hoặc alert state history.

## 16. So sánh trước/sau deployment

Để đánh giá tác động, chọn một cửa sổ baseline trước deploy và một cửa sổ quan sát sau deploy.

Ví dụ:

| Window | Thời gian tương đối | Dùng để |
|---|---|---|
| Pre-deploy | 15 phút trước khi rollout bắt đầu | Baseline traffic, errors, latency |
| Canary | Từ rollout start đến promotion/abort | Đánh giá canary |
| Post-deploy | 30 phút sau khi rollout hoàn tất | Kiểm tra ổn định |
| Recovery | Sau rollback/hotfix | Kiểm tra phục hồi |

### Chỉ số so sánh

- Request rate: traffic có thay đổi đáng kể không?
- Error ratio: tỷ lệ lỗi và số lỗi tuyệt đối.
- p95/p99 latency: độ trễ.
- Saturation: CPU, memory, queue, connection pool.
- Availability/SLI: tỷ lệ requests thành công theo định nghĩa.
- Service health state: Healthy/Degraded/Down/Unknown.

### Tránh so sánh sai

1. Chọn cùng service, environment và cluster scope.
2. So sánh cùng ngày/khung giờ nếu traffic có chu kỳ.
3. Tách canary cluster khỏi clusters chưa rollout.
4. Không so tỷ lệ lỗi khi một cửa sổ không có traffic.
5. Kiểm tra sample count và scrape gaps.
6. Ghi các thay đổi khác xảy ra cùng lúc.
7. Đánh giá cả độ lớn lẫn thời lượng của regression.

Grafana dashboard time shift có thể hữu ích cho một số panel, nhưng không tự hiểu thời điểm deploy. Khi cần so sánh theo từng deployment event, lấy event start/end từ event store và chọn cửa sổ phù hợp, hoặc dùng workflow phân tích riêng có thể tái lập.

## 17. Lọc annotations theo environment, service và rollout stage

Một dashboard có thể có nhiều deployment events trong cùng time range. Nếu annotation query trả tất cả events, markers sẽ dày và khó đọc.

### Scope annotations

- Environment phải khớp variable dashboard.
- Service filter phải hỗ trợ Multi-value theo đúng formatter.
- Cluster nên được đưa vào tags hoặc text khi rollout theo cụm.
- Chỉ truy vấn event type cần thiết, ví dụ deployment, rollback, config change.
- Giới hạn time range bằng annotation query.
- Không đưa raw event payload lớn vào tooltip.

### Chọn tags có ích

| Tag | Dùng để lọc | Ghi chú |
|---|---|---|
| environment | staging/production | Scope chính |
| cluster | prod-hcm-01 | Phân biệt rollout từng cụm |
| service | checkout-api | Service ownership |
| result | failed/rolled_back | Lọc kết quả |
| stage | canary/full | Phân biệt rollout phase |

Không dùng commit SHA hoặc deploy ID làm tag nếu có quá nhiều values và không cần lọc theo từng ID. Các field chi tiết vẫn có thể nằm trong text hoặc event table.

### Annotation text gọn

Ví dụ:
 
~~~text
checkout-api 2.8.0 — canary started
checkout-api 2.8.0 — canary failed
checkout-api 2.7.9 — rollback completed
~~~

Text nên cho người xem biết service, version, stage và result ngay trong tooltip. Link chi tiết mở CI/CD record.

## 18. Biểu diễn nhiều deployment cùng lúc

Khi có nhiều service, annotations có thể chồng lên nhau. Cần chọn cách biểu diễn phù hợp với số lượng events:
 
- Một dashboard overview: chỉ hiện events quan trọng (started, promoted, failed, rollback).
- Một dashboard theo service: hiện mọi stage transition trong time range.
- Một rollout detail dashboard: lọc theo deploy ID và hiển thị toàn bộ lifecycle.
- Một deployment table: luôn giữ danh sách có thể sort/filter, kể cả khi markers chồng lấn.

### Tránh annotation overload

Nếu một rollout có 50 pods và mỗi pod phát một event, không nên tạo 50 markers trên overview. Gộp theo service/cluster/stage ở event store hoặc query, đồng thời giữ chi tiết ở deployment table/CI/CD. Một marker tổng hợp cần giữ số lượng và kết quả, ví dụ “checkout-api canary: 48/50 pods ready”.
 
### Rollout theo từng cluster

Nếu rollout chạy song song ở ba clusters, dùng ba regions riêng hoặc ba hàng trong rollout table. Đừng gộp thành một region nếu start/end và kết quả khác nhau. Một cluster có thể rollback trong khi hai cluster còn lại tiếp tục rollout.

## 19. Tạo recording rule cho trạng thái sức khỏe

Nếu nhiều dashboard cần cùng một service state, không nên sao chép một biểu thức phức tạp và thresholds khác nhau vào từng panel. Có thể chuẩn hóa bằng recording rule hoặc health evaluator.

Ví dụ rule giả định:
 
~~~yaml
groups:
  - name: service-health
    interval: 30s
    rules:
      - record: service:error_ratio:rate5m
        expr: |
          sum by (environment, cluster, service_name) (
            rate(http_requests_total{status_code=~"5.."}[5m])
          )
          /
          clamp_min(
            sum by (environment, cluster, service_name) (
              rate(http_requests_total[5m])
            ),
            1e-9
          )
~~~

Rule trên chỉ tạo error ratio; nó **chưa phải state code**. Để phát health state, định nghĩa ngưỡng, traffic floor và no-data behavior rõ ràng ở evaluator hoặc các rule riêng. Ví dụ:
 
~~~yaml
      - record: service:health_degraded
        expr: service:error_ratio:rate5m > 0.05
~~~

Rule minh họa cần được bổ sung điều kiện traffic/no-data, labels và trạng thái Down/Maintenance theo chính sách thực tế. Không suy ra Healthy từ absence của degraded series nếu chưa kiểm tra metric existence.

### Tại sao cần thống nhất?

- Dashboard A và B dùng cùng định nghĩa health.
- State timeline không tự tính threshold khác với alert rule.
- Release report có thể đối chiếu health trước/sau deploy.
- Tránh một panel màu xanh trong khi alert rule báo degraded vì hai logic khác nhau.

### Kiểm tra recording rules

1. Xác minh rule được load.
2. Mở Prometheus query UI/Explore và kiểm tra recorded series.
3. Kiểm tra labels environment/cluster/service.
4. Kiểm tra khi traffic bằng 0.
5. Kiểm tra khi input series mất.
6. So với alert rule và health evaluator.
7. Ghi evaluation interval và scrape interval.

## 20. Tạo panel service health cùng deployment annotations

Một panel State timeline có thể dùng query:
 
~~~promql
max by (environment, cluster, service_name) (
  service_health_status{
    environment="$environment",
    cluster=~"${cluster:regex}",
    service_name=~"${service:regex}"
  }
)
~~~

Cấu hình tham khảo:
 
| Setting | Giá trị gợi ý | Lý do |
|---|---|---|
| Visualization | State timeline | Nhìn các khoảng state |
| Query type | Range | Cần lịch sử |
| Legend/Display name | service_name + cluster | Phân biệt rows |
| Value mappings | 0 Down, 1 Degraded, 2 Healthy, 3 Maintenance | State labels |
| No value | Unknown | Không suy diễn missing data |
| Tooltip | All series hoặc single | Điều tra state cùng thời điểm |
| Min interval | Theo evaluation/scrape interval | Tránh lấy mẫu dày vô ích |
| Annotations | Deployment event query | Đối chiếu thay đổi |

Tên setting có thể thay đổi giữa Grafana versions. Chọn row labels/field mapping tương ứng với data frame mà query trả về.

### Một panel không đủ cho mọi tín hiệu

Bố trí các panels riêng:
 
1. Service state timeline.
2. Request rate.
3. Error ratio.
4. p95 latency.
5. Rollout table.
6. Deployment annotations trên các time-series panels.

Nếu annotations được bật ở dashboard-level, xác minh chúng xuất hiện trên các panels cần thiết; panel loại Table/State history có cách hiển thị khác hoặc không hỗ trợ annotation overlay giống Time series. Đừng giả định mọi visualization đều vẽ vertical markers như nhau.

## 21. Bổ sung metrics, logs và traces quanh deployment

### Metrics

Giữ panel overview ở mức service/cluster. Ví dụ:
 
~~~promql
sum by (environment, cluster, service_name) (
  rate(http_requests_total{
    environment="$environment",
    cluster=~"${cluster:regex}",
    service_name=~"${service:regex}"
  }[$__rate_interval])
)
~~~

### Logs

Tìm log theo service và cửa sổ deploy:
 
~~~logql
{environment=~"${environment:regex}", cluster=~"${cluster:regex}", service_name=~"${service:regex}"}
  | json
  | level=~"error|warn"
~~~

Labels và field names phải khớp log pipeline. Nếu deployment event được ghi trong cùng stream, có thể filter event type riêng; không trộn release logs với application logs trong một query không có phân loại.

### Traces

Trong Tempo, dùng service/operation và thời gian quanh event để giới hạn tìm kiếm. Ví dụ TraceQL khái niệm:
 
~~~text
{ resource.service.name = "checkout-api" }
~~~

Đây là query cơ bản minh họa service scope; thêm attributes/conditions theo instrumentation và TraceQL version. Không giả định mọi trace có cùng span attributes.

### Đường correlation

~~~mermaid
flowchart LR
    D["Deployment annotation"] --> M["Metrics around rollout"]
    D --> L["Loki logs by service/time"]
    L --> T["Trace ID / derived field"]
    M --> X["Exemplar, if available"]
    X --> T
    T --> C["Tempo trace detail"]
    D --> R["CI/CD change record"]
~~~

Mục tiêu là giảm bước tìm kiếm trong incident response. Giữ time range, service và environment khi chuyển từ dashboard sang Explore.

## 22. Kiểm tra dashboard provisioning và ownership

Nếu dashboard được quản lý bằng provisioning hoặc GitOps:
 
- Lưu dashboard JSON và annotation query trong source of truth.
- Dùng datasource UID ổn định giữa môi trường theo quy ước.
- Không hard-code UID khác nhau giữa staging/production nếu pipeline có cơ chế mapping.
- Ghi owner và folder permissions.
- Cấp quyền Query cho datasource phù hợp với người xem.
- Kiểm tra links đến CI/CD có hoạt động từ Grafana instance tương ứng.
- Không lưu credentials của event store trong dashboard JSON.
- Đưa annotation query và panel mappings vào review.
 
### Môi trường khác nhau

| Setting | Staging | Production |
|---|---|---|
| Datasource UID | prom-staging | prom-prod |
| Event datasource | deploy-events-stg | deploy-events-prod |
| Default environment | staging | production |
| Folder | Observability / Staging | Observability / Production |
| CI/CD link | Staging release UI | Production change UI |
| Permissions | Team staging | On-call/owner teams |

Các UID trong bảng là ví dụ. Dùng provisioning variables/templating phù hợp; không giả định dashboard JSON export tự động chuyển đúng datasource UID ở môi trường đích.

### Quyền truy cập

Deployment annotations có thể tiết lộ version, change URL, actor hoặc thông tin release. Chỉ chia sẻ những fields được phép; không đưa token, secrets hoặc dữ liệu nhạy cảm vào tooltip. Người xem dashboard vẫn phải có quyền trên datasource và hệ thống CI/CD đích.

## 23. Bài thực hành: dựng dashboard deployment và service health

**Bối cảnh lab:** Một hệ thống có ba services: checkout-api, payment-api và inventory-api; hai environments staging/production; hai clusters production. CI/CD phát deployment events vào PostgreSQL hoặc Loki. Prometheus có request metrics và một metric health state giả lập. Người học cần dựng dashboard cho on-call theo dõi rollout và tình trạng dịch vụ.

Chỉ dùng dữ liệu lab hoặc staging được phê duyệt. Không tạo deployment giả, alert spam hoặc cardinality cao trên production.

### Pha A — Chuẩn bị nguồn dữ liệu

1. Ghi Grafana version và datasource UIDs.
2. Xác nhận Prometheus có request counter, histogram latency và target health.
3. Xác nhận Loki có application logs và/hoặc structured release logs.
4. Nếu dùng PostgreSQL, tạo bảng deployment_events trong database lab.
5. Chọn event source chính; ghi rõ source-of-truth là CI/CD/event store hay Loki.
6. Tạo ít nhất 6 events: started, succeeded, failed, promoted, rollback started và rollback completed.
7. Dùng timestamps UTC và service/environment/cluster thống nhất.
8. Xác minh event time khác ingestion time nếu log pipeline có delay.
9. Kiểm tra datasource permissions cho account học viên.
10. Ghi những fields có thể công khai trong dashboard và những fields cần ẩn.

### Pha B — Chuẩn hóa service health

11. Xác định health semantics cho lab: Down, Degraded, Healthy, Maintenance, Unknown.
12. Tạo hoặc sử dụng metric service_health_status với giá trị 0–3.
13. Tạo samples theo service và cluster qua nhiều thời điểm.
14. Tạo một khoảng thiếu sample để kiểm tra Unknown.
15. Tạo trường hợp scrape target down nhưng service-level health vẫn được đánh giá riêng.
16. Mở Explore và xác minh PromQL trả time series đúng labels.
17. Xác nhận mỗi service/cluster không có nhiều state samples mâu thuẫn cùng timestamp.
18. Ghi evaluation interval và scrape interval.

### Pha C — Tạo dashboard và variables

19. Tạo dashboard mới trong folder lab.
20. Tạo variable environment.
21. Tạo variable cluster phụ thuộc environment.
22. Tạo variable service phụ thuộc environment/cluster.
23. Tạo variable namespace nếu instrumentation cần.
24. Kiểm tra Single/Multi/All và default values.
25. Giới hạn All trong scope được phép.
26. Đặt time range mặc định bao gồm một deployment event.
27. Chọn refresh interval phù hợp; không bật refresh quá nhanh chỉ để demo.
28. Kiểm tra variables không làm event query hoặc panel query mất scope.

### Pha D — Tạo deployment annotations

29. Tạo annotation query từ event store hoặc Loki.
30. Map event time, text và tags.
31. Nếu có started_at/finished_at, thử hiển thị rollout region.
32. Lọc annotations theo environment/service.
33. Dùng text ngắn có service, version, stage và result.
34. Xác minh marker xuất hiện đúng thời điểm UTC.
35. Kiểm tra marker started, failed, succeeded và rollback khác nhau.
36. Nếu annotation query không hỗ trợ một field như mong muốn, dùng event table/alternative mapping theo plugin; ghi limitation.

### Pha E — Tạo service state và metrics panels

37. Tạo State timeline theo service/cluster.
38. Cấu hình Value mappings cho 0–3 và Unknown.
39. Tạo Status history nếu cần góc nhìn state theo từng mốc.
40. Tạo Time series request rate.
41. Tạo Time series error ratio.
42. Tạo p95 latency từ histogram.
43. Bật annotations trên các Time series panels phù hợp.
44. Tạo rollout table có version/stage/result/start/end.
45. Đảm bảo deployment result và service health là hai fields khác nhau.

### Pha F — Correlation và nghiệm thu

46. Thêm Data link từ deployment row tới CI/CD change record.
47. Thêm link từ service tới Logs/Explore theo time range và service.
48. Kiểm tra Loki log có trace ID/derived field nếu pipeline hỗ trợ.
49. Kiểm tra Tempo trace detail trong time window.
50. Chạy các kịch bản: successful deploy, failed canary, rollback, partial rollout, no telemetry và alert firing.
51. So metrics trước/trong/sau deployment.
52. Xác minh dashboard không kết luận nguyên nhân chỉ từ timestamp correlation.
53. Test bằng account Viewer/On-call có quyền phù hợp.
54. Kiểm tra dashboard trên staging và production datasource mapping.
55. Lưu screenshots hoặc evidence đã redacted, ghi UID và version.
56. Bàn giao runbook: event source, state semantics, owners, permissions và known limitations.

### Bằng chứng cần nộp

| Hạng mục | Tiêu chí |
|---|---|
| Deployment event schema | Có ID, timestamps, environment/cluster/service/version/result |
| Event source | Có source-of-truth và retention rõ |
| Annotations | Marker/region đúng thời gian, text và tags |
| Service state | Có mapping 0–3 và Unknown |
| Metrics | Request rate, error ratio, latency |
| Rollout table | Phân biệt stage/result với service health |
| Correlation | Logs/Traces/CI links có scope |
| Partial rollout | Hiển thị đúng trạng thái từng cluster |
| Missing telemetry | Không suy diễn thành Healthy/Down |
| Permissions | Viewer truy cập đúng nguồn và links |
| Reproducibility | Có Grafana version, datasource UIDs, dashboard UID |
| Handover | Runbook và limitations |

## 24. Ma trận kiểm thử tình huống vận hành

| ID | Scenario | Kết quả mong đợi |
|---|---|---|
| D01 | Deployment started | Có marker tại thời điểm bắt đầu |
| D02 | Deployment có start/end | Có region rollout đúng khoảng |
| D03 | Deployment succeeded, service Healthy | Deployment và health đều thể hiện riêng |
| D04 | Deployment succeeded, service Degraded | Không coi pipeline success là service healthy |
| D05 | Deployment failed | Marker/result failed hiển thị |
| D06 | Rollback started/completed | Có lifecycle markers riêng |
| D07 | Canary chỉ ở một cluster | Chỉ cluster đó có event |
| D08 | Multi-cluster rollout | Mỗi cluster có thời gian/result riêng |
| D09 | Một cluster thất bại, cluster khác thành công | Không aggregate che giấu partial failure |
| D10 | Service health chuyển Degraded sau deploy | Timeline và metrics cho thấy chuyển trạng thái |
| D11 | Health trở lại Healthy sau rollback | Timeline thể hiện recovery |
| D12 | Không có health sample | Unknown/No data, không phải Healthy |
| D13 | Scrape target down | Phân biệt scrape availability và service health |
| D14 | No traffic | Không tự kết luận error ratio bằng 0 nghĩa là khỏe |
| D15 | Event log đến trễ | Dùng event timestamp, không dùng ingestion time nếu không đúng semantics |
| D16 | Event thiếu finished_at | Hiển thị point/ongoing event theo thiết kế |
| D17 | Duplicate event delivery | Deduplicate bằng event_id ở nguồn/query nếu cần |
| D18 | Deployment events quá nhiều | Overview chỉ hiện event quan trọng, table giữ chi tiết |
| D19 | Time range không chứa deployment | Không hiển thị marker ngoài range |
| D20 | Environment đổi | Annotations, metrics và state cùng đổi scope |
| D21 | Service Multi-value | Query và annotation lọc đúng danh sách service |
| D22 | All cluster | Chỉ trả dữ liệu trong phạm vi được phép |
| D23 | Annotation query lỗi | Có lỗi rõ ràng, không giả vờ không có deployment |
| D24 | Event store mất kết nối | Health panels vẫn có thể hoạt động; ghi nguồn event unavailable |
| D25 | Loki parser không đọc JSON | Không mất event âm thầm; Query Inspector chỉ ra parse issue |
| D26 | CI/CD URL không có quyền | Dashboard vẫn đọc được event, link báo cần access |
| D27 | Timezone local/UTC sai | Test phát hiện lệch marker, chuẩn hóa UTC |
| D28 | Alert firing sau pending period | Timestamp alert độc lập với deploy |
| D29 | State mapping bị đảo màu | Test value mapping và labels |
| D30 | Dashboard Viewer | Chỉ thấy dashboard/datasource mà role được phép |
| D31 | State metric có nhiều replicas | Aggregation theo semantics đã định nghĩa |
| D32 | Deployment marker chồng nhau | Tooltip/tags/table giúp phân biệt |
| D33 | Rollout version cũ/mới | Bảng version_from/to đúng |
| D34 | Annotation text dài | Tooltip vẫn đọc được, không chứa JSON nhạy cảm |
| D35 | Rollout region kéo dài | timeEnd đúng và không phủ quá khoảng thực |
| D36 | Metric labels có deploy_id mới liên tục | Không dùng metric làm event store |
| D37 | Logs có trace ID | Data link mở đúng trace nếu có |
| D38 | Metrics có exemplar | Trace link hoạt động nếu datasource hỗ trợ |
| D39 | Staging/production datasource mapping | Không trỏ nhầm event source |
| D40 | Dashboard provisioning | Query/annotations/UID được quản lý đúng source-of-truth |

### Tiêu chí PASS

- Deployment events và service state hiển thị riêng.
- Annotations có timestamp, text và scope đúng.
- Partial rollout không bị che bởi service-level aggregation.
- No data không được map thành Healthy/Down một cách tùy tiện.
- Metrics/logs/traces links dẫn tới đúng service/time range.
- Người xem không được cấp quyền vượt phạm vi của Grafana/datasource/CI/CD.
- Các test negative không gây ghi dữ liệu ngoài lab.

## 25. Troubleshooting: marker sai thời gian hoặc state không đúng

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không thấy deployment annotation | Query chưa bật/lưu hoặc time range không chứa event | Kiểm tra Annotations settings và query |
| Marker lệch vài phút | Timezone/event time vs ingestion time | Chuẩn hóa UTC, kiểm tra timestamp source |
| Marker không có tooltip | Mapping text/fields không đúng | Kiểm tra annotation query output |
| Không có rollout region | Thiếu timeEnd/finished_at hoặc plugin không map | Kiểm tra field mapping; dùng point nếu chưa có end |
| Mọi deployment cùng một màu | Result không được đưa vào text/tags hoặc style | Phân loại theo result, dùng table rõ ràng |
| Markers quá dày | Query lấy pod-level events trên overview | Aggregate theo service/cluster, drill-down |
| Annotations không lọc theo service | Variable interpolation sai hoặc field tags thiếu | Kiểm tra query sau nội suy |
| SQL annotation query lỗi | Macro/column alias/formatter sai | Kiểm tra plugin docs và Query Inspector |
| Loki query có log nhưng không có annotation | Query chưa cấu hình ở Dashboard annotations | Thêm annotation query, map timestamp/text |
| Dashboard event table có data nhưng marker trống | Annotation query dùng time field khác | Xem schema yêu cầu của plugin |
| State timeline luôn Down | State mapping hoặc query aggregation sai | Kiểm tra raw values trong Explore |
| State timeline luôn Healthy | Default value/No data bị fill sai | Biểu diễn null thành Unknown |
| Một cluster Down nhưng service tổng thể Healthy | Aggregate mất cluster dimension | Giữ cluster trong series/table |
| Scrape target up=0 nhưng service vẫn phục vụ | Scrape failure không đồng nghĩa service outage | Đặt tên panel scrape availability |
| Service health thay đổi quá nhanh | Health evaluator không có hysteresis | Xem window, debounce và evaluation policy |
| State panel có nhiều rows trùng | Nhiều evaluator/replicas | Xác định aggregation/unique label |
| State panel mất lịch sử | Range query/retention không đủ | Kiểm tra time range, scrape và retention |
| Deployment succeeded nhưng health degraded | Pipeline success không đo user-facing health | Hiển thị hai state riêng, điều tra metrics |
| Rollback marker không có version | Event schema thiếu version_from/to | Chuẩn hóa producer |
| CI/CD link mở sai release | URL mapping/UID sai | Kiểm tra field value và allowlist |
| Link mở được nhưng 403 | Người xem thiếu quyền CI/CD | Cấp access theo quy trình CI/CD |
| Trace link không mở | Trace ID/derived field hoặc datasource mapping sai | Kiểm tra log parsing và Tempo UID |
| Dashboard không có logs sau deploy | Time range/selector/retention sai | Query Loki trực tiếp trong Explore |
| Annotation query quét quá rộng | Thiếu time/environment/service filters | Giới hạn query |
| Release events làm metric cardinality tăng | deploy_id/version/commit label | Chuyển event details sang logs/event store |
| Annotation lộ thông tin nhạy cảm | Text chứa actor/URL/payload không duyệt | Redact fields, review access |
| Dashboard staging hiển thị production deploy | Datasource UID/variable default mapping sai | Kiểm tra provisioning và datasource |
| Dashboard thiếu events cũ | Event retention/pagination/query limit | Kiểm tra nguồn lịch sử |
| Alert marker trùng thời gian deploy | Trùng hợp thời gian, không chứng minh quan hệ | Điều tra evidence khác |
| Panel time series không hiện annotations | Panel visualization/config không hỗ trợ overlay giống nhau | Kiểm tra panel type, dashboard annotation settings |

### Trình tự chẩn đoán

1. Kiểm tra event có tồn tại trong source-of-truth.
2. Kiểm tra event timestamp/timezone và query time range.
3. Chạy annotation query riêng trong datasource.
4. Kiểm tra field mapping time/timeEnd/text/tags.
5. Kiểm tra variables, filters và permissions.
6. Đối chiếu health raw metric trong Explore.
7. Kiểm tra Value mappings, null handling và aggregation.
8. Kiểm tra panel type, dashboard annotations và data links.
9. Ghi lại limitation theo Grafana/plugin version.

## 26. Câu hỏi tự đánh giá

1. Deployment event khác service health state ở điểm nào?
2. Vì sao deployment succeeded không có nghĩa service Healthy?
3. Khi nào dùng annotation point và khi nào dùng time region?
4. Event schema tối thiểu nên có những timestamps và identifiers nào?
5. Vì sao cần event_id ổn định?
6. Event time khác ingestion time như thế nào?
7. Tại sao không dùng deploy_id/commit_sha làm Prometheus labels lâu dài?
8. Event store, Loki và Grafana annotations API có trade-offs nào?
9. Annotation query cần map những fields nào?
10. Vì sao query phải giới hạn theo time range và service?
11. State timeline khác Status history trong cách đọc ra sao?
12. Vì sao No data không được map thành Down hoặc Healthy tùy tiện?
13. Metric up đo điều gì và không đo điều gì?
14. Vì sao cần health evaluator/recording rule thống nhất?
15. Khi rollout nhiều cluster, vì sao phải giữ cluster dimension?
16. Aggregate max theo service có thể che giấu tình huống nào?
17. Cách hiển thị rollout partial failure?
18. Nên đặt những metrics nào cạnh deployment annotations?
19. Vì sao cần xem request rate cùng error ratio?
20. Histogram quantile p95 cần bucket data như thế nào?
21. Vì sao marker và metric spike cùng thời điểm chưa đủ chứng minh nguyên nhân?
22. Dashboard nên có những panels nào cho on-call?
23. Data links từ deployment table cần kiểm soát điều gì?
24. Tại sao link CI/CD không tự cấp quyền truy cập?
25. Alert firing time có nhất thiết bằng deployment start time không?
26. Khi nào dùng recording rule cho service state?
27. Làm thế nào tránh annotation overload?
28. Cần kiểm tra gì khi Loki log query có kết quả nhưng annotation không xuất hiện?
29. Làm thế nào phân biệt scrape failure với service outage?
30. Điều kiện nào phải PASS trước khi bàn giao dashboard integrated practice?

## 27. Checklist nghiệm thu dashboard deployment và service health

1. **Event schema:** có event ID, event type, start/end, environment, cluster, namespace, service, version và result.
2. **Source of truth:** xác định CI/CD/event store/Loki là nguồn lịch sử chính.
3. **Timestamp:** dùng UTC, phân biệt event time và ingestion time.
4. **Event point/region:** chọn đúng semantics, không tự bịa finished time.
5. **Annotations:** query có time filter, tags, text và scope rõ.
6. **Annotation volume:** overview chỉ hiện events quan trọng, chi tiết ở table/detail.
7. **State model:** Down/Degraded/Healthy/Maintenance/Unknown có định nghĩa.
8. **State source:** service health không bị đánh đồng với scrape up.
9. **Value mappings:** labels và colors nhất quán.
10. **Missing data:** Unknown/No data không tự biến thành Healthy.
11. **Multi-cluster:** giữ cluster khi điều tra partial rollout.
12. **Metrics:** request rate, error ratio, latency và saturation có scope đúng.
13. **Time windows:** có baseline, canary, post-deploy và recovery.
14. **Alerts:** alert transitions độc lập với deploy timestamps.
15. **Logs:** query theo service/time, không tải raw logs quá rộng.
16. **Traces:** trace links đúng datasource, service và time range.
17. **Deployment table:** có version, stage, result, start/end và change URL.
18. **Data links:** URL được kiểm soát, không chứa secrets.
19. **Variables:** environment/cluster/service scope đúng, Multi/All có kiểm thử.
20. **Permissions:** dashboard, datasource và CI/CD access được xác minh.
21. **Provisioning:** datasource UIDs, dashboard UID và source-of-truth ổn định.
22. **Partial rollout:** một cluster fail không bị che bởi cluster khác.
23. **No traffic:** error ratio và availability không bị diễn giải sai.
24. **Performance:** annotation/event query giới hạn time range; panels overview không quá nặng.
25. **Testing:** chạy đủ D01–D40 hoặc đánh dấu Not Applicable có lý do.
26. **Evidence:** lưu query, screenshots và results đã redacted.
27. **Ownership:** có owner cho event schema, health state và dashboard.
28. **Runbook:** có hướng dẫn điều tra deploy-related incident.
29. **Limitations:** ghi rõ feature/version/plugin/backend chưa hỗ trợ.
30. **Review:** on-call và release owner xác nhận dashboard dùng được.

**Ghi nhớ:** Dashboard tích hợp phải cho thấy **điều gì đã được triển khai, dịch vụ đang ở trạng thái nào và các tín hiệu vận hành thay đổi ra sao trên cùng một trục thời gian**. Deployment annotations cho biết mốc thay đổi; State timeline/Status history cho biết service state; metrics, logs, traces và alerts cung cấp bằng chứng để điều tra. Giữ deployment lifecycle và service health thành hai luồng riêng, giữ cluster/service scope khi cần, và không coi tương quan thời gian là quan hệ nhân quả đã được chứng minh.

### Tài liệu tham khảo chính thức

- [Grafana — Annotations](https://grafana.com/docs/grafana/latest/dashboards/build-dashboards/annotate-visualizations/).
- [Grafana — State timeline visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/state-timeline/).
- [Grafana — Status history visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/status-history/).
- [Grafana — Time series visualization](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/time-series/).
- [Grafana — Table visualization and data links](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/visualizations/table/).
- [Grafana — Data links](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-data-links/).
- [Grafana — Loki query editor](https://grafana.com/docs/grafana/latest/datasources/loki/query-editor/).
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/).
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/).
- [Grafana — Dashboard provisioning](https://grafana.com/docs/grafana/latest/administration/provisioning/).
- [Grafana — Explore logs and traces](https://grafana.com/docs/grafana/latest/explore/).
- [Grafana Tempo — TraceQL](https://grafana.com/docs/tempo/latest/traceql/).
