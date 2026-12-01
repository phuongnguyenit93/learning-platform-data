# Cung cấp dashboard phù hợp với nhu cầu nhóm phát triển

Một lập trình viên tạo dịch vụ `billing-api` từ **golden path “HTTP API”** của Internal Developer Platform (IDP). Dashboard mặc định hiện CPU, RAM, số pod và vài biểu đồ tổng hợp. Khi khách hàng báo thanh toán chậm, lập trình viên vẫn không biết **tỷ lệ lỗi đang tăng hay không, endpoint nào chậm, từ lúc nào, sau bản deploy nào và có thể mở trace/log liên quan ở đâu**. Trong khi đó, một nhóm vận hành background worker dùng cùng dashboard HTTP nên không thể thấy **tuổi message trong hàng đợi, số job thử lại và thời gian hoàn thành tác vụ**.

Dashboard chỉ thực sự hữu ích khi phục vụ một **câu hỏi và quyết định cụ thể** của người sử dụng. Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, IDP là **sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn, với service catalog, template, self-service API và chính sách bảo vệ. Dashboard phải là một phần của trải nghiệm ấy: **được cấp ngay khi tạo service, chọn theo loại workload, lọc đúng môi trường, gắn đúng owner, có liên kết điều tra và có khả năng tùy biến an toàn**.

Bài thuộc chương **Quan sát ứng dụng** giải thích cách thiết kế dashboard theo nhu cầu thật của nhóm phát triển, biến logs/metrics/distributed traces thành giao diện có hành động, tự động hóa dashboard-as-code trong golden path, quản lý quyền/chi phí, kiểm thử và đo trải nghiệm sử dụng. Các tên metric, đường dẫn, lệnh và cấu hình sau đây là **ví dụ minh họa**, không phải API hay schema mặc định của một nền tảng đang tồn tại.

## 1. Dashboard là giao diện ra quyết định, không phải bộ sưu tập biểu đồ

Một dashboard tốt giúp người xem hoàn thành chuỗi câu hỏi:

1. **Có sự cố hay suy giảm chất lượng không?** Tình trạng dịch vụ, SLI/SLO, tỷ lệ lỗi, latency và xu hướng.
2. **Mức ảnh hưởng là gì?** Môi trường, API route, nhóm traffic, hàng đợi, dependency hoặc phiên bản chịu ảnh hưởng.
3. **Điều gì đã thay đổi?** Release, cấu hình, tài nguyên, rollout và dependency gần thời điểm sự cố.
4. **Nên điều tra ở đâu?** Logs và traces đã lọc theo service/environment/time; runbook và owner.
5. **Ai cần hành động?** Service owner/on-call, người có quyền xử lý và đường escalation.

Nếu dashboard chỉ trả lời “CPU đang 80%” mà không giúp phân biệt **hệ quả hay nguyên nhân**, developer dễ phải chuyển qua nhiều công cụ để tự ghép bối cảnh.

### 1.1. Ba cấp độ dashboard nên tách biệt

| Cấp độ | Người sử dụng | Câu hỏi chủ đạo | Ví dụ |
|---|---|---|---|
| **Service health** | Lập trình viên, người trực vận hành | Người dùng có đang bị ảnh hưởng không? | Rate, error, duration, SLO |
| **Diagnostic / dependency** | Người debug, developer phụ trách thành phần | Tắc nghẽn nằm ở đâu? | Database latency, thread pool, queue backlog, pod restarts |
| **Platform / fleet** | Platform Team, chủ sở hữu golden path | Những dịch vụ nào đang thiếu quan sát hoặc vi phạm chuẩn? | Collector drops, dashboard coverage, ingest cost, metadata drift |

Không nên nhét mọi cấp vào một màn hình. Một developer mở trang service cần **health trước, giải thích tiếp, rồi chi tiết khi cần**. Platform Team cần góc nhìn fleet để phát hiện lỗi template, nhưng không phải mọi chi tiết đội nền tảng cần thấy đều phù hợp với dashboard service của lập trình viên.

### 1.2. “Dashboard có sẵn” khác “dashboard sử dụng được”

Một golden path đã tạo được link dashboard nhưng vẫn chưa đạt nếu:

- Link mở ra trang trống vì metric names không khớp với exporter đang chạy.
- Dashboard lọc `billing-api` mà gộp cả `staging` và `production`.
- Người mới tạo service không có quyền mở log/trace.
- Biểu đồ request duration hiển thị milliseconds như seconds.
- Route chứa user ID gây hàng chục nghìn series, không thể truy vấn.
- Panel báo “Không có dữ liệu” nhưng không phân biệt service không có traffic với pipeline hỏng.
- Alert gửi team cũ vì service đã chuyển owner.

**Tiêu chí của IDP là khả năng tự chẩn đoán sau deploy**, không chỉ thành công khi import một JSON dashboard.

## 2. Bắt đầu từ người sử dụng và “công việc cần làm”

Không phải mọi nhóm phát triển đều có cùng nhiệm vụ. Khi chọn dashboard mặc định, cần xác định **persona, thời điểm dùng và hành động tiếp theo**.

| Persona | Khi mở dashboard | Thứ cần thấy đầu tiên | Hành động tiếp |
|---|---|---|---|
| **Developer vừa deploy** | Xác minh service chạy đúng | Request thật/synthetic, lỗi, release hiện tại | Mở trace/log của phiên bản mới |
| **Service on-call** | Nhận alert/incident | SLO burn, error rate, latency, phạm vi tác động | Triage và chạy runbook |
| **Developer điều tra regression** | So sánh trước/sau deploy | p95/p99 latency, dependency, release markers | Mở slow traces và diff config |
| **Backend engineer phụ trách worker** | Job chậm/bị backlog | Queue age, depth, processing duration, retry/failure | Phân biệt thiếu worker và lỗi dependency |
| **Tech lead/service owner** | Review chất lượng mỗi tuần | SLO, incidents, error budget, growth trend | Ưu tiên kỹ thuật và capacity |
| **Platform engineer** | Cải thiện golden path | Tỷ lệ services có telemetry, Collector health | Sửa template/pipeline dùng chung |
| **Developer của preview environment** | Kiểm tra nhánh PR | Service/preview instance, các lỗi sau deploy | Debug trước khi merge |

### 2.1. Lấy câu hỏi thực tế làm đầu vào thiết kế

Một cuộc khảo sát ngắn với đội dùng thử có thể hỏi:

- Khi bản deploy gặp lỗi, bạn cần biết điều gì trong **30 giây đầu**?
- Trong lần trực gần nhất, bạn đã chuyển giữa bao nhiêu công cụ để tìm nguyên nhân?
- Bạn muốn xem traffic của cả service hay một route/worker/queue cụ thể?
- Ai được quyền xem lỗi production, logs chứa dữ liệu nhạy cảm và traces liên dịch vụ?
- Bạn có cần so sánh hôm nay với hôm qua hoặc trước/sau release?
- Biểu đồ nào bạn thực sự dùng để đưa ra quyết định, biểu đồ nào chưa từng mở?

Đội nền tảng nên bắt đầu với **dashboard tối thiểu phục vụ phần lớn tác vụ**, sau đó cho phép đội ứng dụng mở rộng theo profile. Không nên đóng gói vài chục panel chỉ vì hệ thống metrics có thể trả chúng.

## 3. Phân loại workload trước khi chọn bộ panel

HTTP API, asynchronous worker, batch process, message consumer và preview environment có những **định nghĩa “khỏe” khác nhau**.

| Loại workload | Tín hiệu quan trọng | Điều không nên mặc định áp dụng |
|---|---|---|
| **HTTP/gRPC API** | Request rate, error rate, duration, availability/SLI, dependency | Queue metrics nếu service không có queue |
| **Background worker** | Jobs/s, failure/retry, processing time, backlog, queue age | HTTP success rate làm SLO chính |
| **Event consumer** | Consumer lag, throughput, age of oldest event, handling errors | Số message nhận bằng số message hoàn thành |
| **Scheduled batch** | Lần chạy cuối, thành công/thất bại, duration, freshness, trễ lịch | “Không có traffic” là lỗi mặc định |
| **Data pipeline** | Input/output volume, freshness, lag, validation failures, completeness | Chỉ CPU/memory không phản ánh dữ liệu đúng |
| **Preview/sandbox** | Khởi tạo thành công, lỗi từ PR, resource TTL, dịch vụ đã có traffic | On-call paging production và SLO nghiêm ngặt như production |
| **Database dependency** | Query duration/error, connection saturation, locks theo quyền | Toàn bộ query text hoặc credentials trên dashboard |

Có thể cung cấp **dashboard profile** như `http-service-v2`, `worker-v1`, `scheduled-job-v1`, `preview-v1`. Một service có cả HTTP API và worker có thể cần **hai dashboard workload** dưới cùng trang service trong catalog.

### 3.1. HTTP API: nhìn người dùng trước, hạ tầng sau

Đối với HTTP API, mô hình **RED** rất hữu ích:

- **Rate:** số request theo thời gian, theo route pattern và môi trường.
- **Errors:** tỷ lệ thất bại theo định nghĩa chất lượng của service, không nhất thiết mọi 4xx đều là lỗi hệ thống.
- **Duration:** phân phối latency (p50/p95/p99), không chỉ thời gian trung bình.

Panel tiếp theo có thể là saturation (CPU, memory, connection pool), dependency latency, throttling, GC hoặc pod restarts. Không nên đặt CPU làm “sức khỏe chính” vì có lúc CPU cao mà mọi request vẫn đạt SLO, hoặc CPU thấp vì hệ thống đang lỗi không nhận được traffic.

### 3.2. Worker và message consumer: backlog cần thời gian chờ

Một queue có 1.000 message chưa chắc xấu nếu tốc độ xử lý 10.000 message/s; nhưng queue 100 message có tuổi lâu nhất 30 phút có thể là sự cố nghiêm trọng. Vì thế nên hiển thị cả:

- **Queue depth** và **age of oldest unprocessed message**.
- Jobs consumed/completed/failed per time window.
- Retry count, retry reasons và dead-letter queue.
- Processing duration và active/available workers.
- Thời gian từ event được tạo đến khi người dùng nhìn thấy kết quả (*end-to-end completion latency*).
- Dependency latency/throttling nếu làm backlog tăng.

**Không gộp “message đã được nhận” với “công việc nghiệp vụ đã hoàn thành”**: một job có thể retry, bị hủy hoặc tạo tài nguyên một phần.

### 3.3. Batch và scheduled jobs: freshness quan trọng hơn lưu lượng

Một job chạy mỗi đêm nên có:

- Kết quả **lần chạy cuối** và thời gian bắt đầu/kết thúc.
- **Next expected run** hoặc dấu hiệu trễ lịch.
- Execution duration so với baseline và deadline.
- Số bản ghi xử lý, data quality, freshness và lỗi có thể retry.
- Mã job/run để truy vấn log/trace.
- Trigger/source, version và owner của schedule.

Báo “service down” chỉ vì không có request HTTP ở một scheduled job là sai ngữ nghĩa.

## 4. Bố cục dashboard theo trình tự điều tra

Một thiết kế có chủ đích nên đi từ **tổng quan → phân rã → bằng chứng → hành động**.

~~~mermaid
flowchart TD
    A["Service catalog: chọn service và environment"] --> B["Service overview: health + SLI/SLO"]
    B --> C{"Có triệu chứng?"}
    C -->|Error tăng| D["Lọc route / status class / release"]
    C -->|Latency tăng| E["Histogram, dependency, queue"]
    C -->|No data| F["Kiểm tra traffic và telemetry pipeline"]
    D --> G["Deep link tới logs / traces cùng time range"]
    E --> G
    F --> H["Collector/SDK/metadata troubleshooting"]
    G --> I["Runbook + owner + hành động khắc phục"]
    H --> I
~~~

### 4.1. Các vùng trên một trang HTTP service

| Vùng | Panel/metadata | Mục đích |
|---|---|---|
| **Header** | Service, owner, on-call, environment, version, khoảng thời gian, link catalog | Chắc chắn đang xem đúng đối tượng |
| **Health** | Availability/SLI, error rate, request rate, latency | Xác định mức ảnh hưởng |
| **Changes** | Deployment markers, rollback/feature flag events | Liên hệ biến động với thay đổi |
| **Breakdown** | Top failing/slow routes, status class, version | Khoanh vùng |
| **Dependencies** | Database/HTTP client errors/latency, queue state | Tìm nguyên nhân |
| **Runtime** | Pod restarts, saturation, connection pools | Điều tra năng lực |
| **Evidence** | Links logs/trace, exemplar, correlation, recent incidents | Tìm bằng chứng |
| **Actions** | Runbook, status page, escalation, quyền thao tác được phép | Quyết định bước tiếp theo |

Với worker, vùng **Health** thay bằng throughput/lag/failure và completion SLI; các vùng còn lại vẫn có thể dùng cấu trúc tương tự.

### 4.2. Chọn độ chi tiết vừa đủ

- Mặc định **không trộn môi trường**; production nên có cảnh báo/đánh dấu dễ thấy để tránh nhầm.
- Mặc định **không có hàng chục bộ lọc**; chỉ service, environment, time range, có thể route/component.
- Khi user thay time range, tất cả panel và deep link phải cập nhật cùng mốc.
- Sử dụng cùng unit ở các panel, nêu rõ denominator và loại request được tính.
- Với panel percentile, hiển thị cả request volume để tránh kết luận từ vài mẫu nhỏ.
- Với error, phân biệt **lỗi do hệ thống** với **từ chối nghiệp vụ được kỳ vọng**, tùy contract SLI.
- Không cho phép một panel “No Data” bị hiểu ngầm là “0 errors”.

## 5. Dữ liệu và định danh phải đúng trước khi vẽ đẹp

Một dashboard chỉ đáng tin khi logs, metrics và traces đều có **service identity và environment** đúng.

| Trường | Mục đích | Nguồn thẩm quyền gợi ý |
|---|---|---|
| `catalogEntityId` | ID bền vững của service | Service catalog |
| `service.name` / `service.namespace` | Phân nhóm telemetry | Golden path/deployment metadata |
| `deployment.environment.name` | Dev/staging/production/preview | Deployment target được nền tảng cấp |
| `service.version` | So sánh trước/sau release | Build artifact/deployment |
| `component` | API/worker/consumer | Runtime profile đã đăng ký |
| `clusterId` và workload metadata | Drill-down runtime | Orchestrator/Collector enrichment |
| `ownerTeamId` và `onCallPolicyRef` | Hướng xử lý | Catalog/on-call resolver |
| `telemetryProfileVersion` | Contract metrics và dashboard | Platform registry |

`catalogEntityId`, `ownerTeamId` hay `component` có thể là custom attributes nội bộ, không được ngầm coi là thuộc tính chuẩn OpenTelemetry. **Owner trong telemetry do app tự gửi không phải bằng chứng phân quyền**; quyền xem và alert routing cần dùng catalog/IAM đáng tin.

### 5.1. Tên service không phải khóa toàn cục

Hai team có thể cùng đặt tên `api`. Cùng `billing-api` tồn tại tại `staging` và `production`. Vì vậy, truy vấn đúng cần scope ít nhất theo **tenant/catalog identity/environment**, không chỉ một label `service.name`.

Trong triển khai thực, backend observability phải xác minh tenant và quyền đọc theo object. Một URL có tham số `service=billing-api` không thay thế authorization.

### 5.2. Đổi tên, chuyển owner và thay phiên bản

- Giữ **catalog ID ổn định** khi service đổi tên, duy trì alias/query mapping cho telemetry cũ.
- Dashboard lấy **owner/on-call hiện tại** khi cần hành động; báo cáo lịch sử có thể dùng owner tại thời điểm xảy ra sự kiện.
- Hiển thị deploy version dưới dạng context, không tạo một dashboard mới cho mỗi release nếu service-level view cần liên tục.
- Nếu metadata bị thiếu hoặc sai, hiển thị tình trạng **identity mismatch/no telemetry** thay vì âm thầm gộp dữ liệu sang service gần giống.

## 6. Thiết kế SLI/SLO trước khi làm panel cảnh báo

**Service Level Indicator (SLI)** là phép đo chất lượng, ví dụ tỷ lệ request hợp lệ được phục vụ thành công. **Service Level Objective (SLO)** là mục tiêu của SLI trong một khoảng thời gian, ví dụ tỷ lệ thành công tối thiểu trong 28 ngày.

Dashboard giúp hiểu SLO, nhưng **SLI phải phản ánh điều người dùng trải nghiệm**, không đơn thuần là CPU hoặc số pod sẵn sàng.

### 6.1. Chọn SLI theo workload

| Workload | SLI gợi ý | Phải định nghĩa rõ |
|---|---|---|
| HTTP API | Tỷ lệ request hợp lệ không thất bại do server | Request hợp lệ, loại status tính là error, excluded routes |
| HTTP API latency | Tỷ lệ request đạt ngưỡng latency | Route, ngưỡng, population và time window |
| Worker | Tỷ lệ job hoàn thành trước deadline | Khi nào tính bắt đầu/kết thúc, retry/cancel |
| Event consumer | Tỷ lệ event được xử lý trong thời hạn | Age/freshness, điều kiện thành công |
| Data pipeline | Tỷ lệ dữ liệu đúng và đến đúng hạn | Nguồn dữ liệu, completeness, validation |
| Preview environment | Tỷ lệ tạo môi trường thành công và sẵn sàng trong hạn | Provisioning lifecycle, TTL và teardown |

**Không nên dùng “HTTP 2xx / tất cả request” một cách máy móc.** Các phản hồi 3xx hoặc 4xx được kỳ vọng có thể là hành vi đúng; một số 429 từ throttling có thể tác động SLO tùy contract.

### 6.2. SLO và error budget trên dashboard

Với một SLO khả dụng 99,9% trong một cửa sổ đã chọn, **error budget** là 0,1% số request hợp lệ trong cửa sổ đó, theo mô hình request-based SLI. Đội ứng dụng có thể theo dõi tốc độ tiêu thụ error budget thay vì chỉ nhìn error rate tức thời.

| Panel | Giá trị hành động |
|---|---|
| Current SLI vs objective | Dịch vụ đang đáp ứng mục tiêu không? |
| Error budget remaining | Còn bao nhiêu dư địa rủi ro? |
| Burn rate (theo nhiều cửa sổ) | Suy giảm có đủ nghiêm trọng để page ngay? |
| SLI volume/denominator | Có đủ mẫu để kết luận không? |
| Recent SLO-impacting incidents | Đã có chuỗi vấn đề lặp lại? |

Mục tiêu và ngưỡng cảnh báo cần được thống nhất với service owner và mức ảnh hưởng người dùng. **Không áp chung 99,9% cho mọi preview, batch và production API** chỉ để dashboard có cùng số.

### 6.3. Dashboard khác alert

Dashboard hỗ trợ **khám phá và chẩn đoán**; alert yêu cầu **người có trách nhiệm thực hiện hành động**. Một panel CPU 90% chưa chắc đáng page; một SLO burn nghiêm trọng có thể đáng page kể cả CPU bình thường.

Alert nên có: điều kiện có nghĩa, severity, owner/on-call, đường dẫn dashboard cùng time range, runbook và cơ chế tránh noise. Dashboard cần hiển thị alert context, nhưng **không phải mọi panel đều cần alert**.

## 7. Ví dụ metric contract và PromQL cho HTTP service

Ví dụ dùng một **schema Prometheus-compatible được chuẩn hóa riêng cho IDP**, tránh ngộ nhận metric name của từng OpenTelemetry exporter luôn giống nhau. Giả sử nền tảng công bố:

~~~text
idp_http_requests_total{
  catalog_entity_id, environment, route, method, status_class
}

idp_http_server_request_duration_seconds_bucket{
  catalog_entity_id, environment, route, method, le
}

idp_http_server_request_duration_seconds_count{
  catalog_entity_id, environment, route, method
}
~~~

Tên, đơn vị và labels là **hợp đồng minh họa**. Trong thực tế OTel HTTP semantic conventions và cách backend ánh xạ histograms/counters có thể khác; dashboard-as-code phải pin metric mapping/version và có contract tests.

### 7.1. Rate request trong 5 phút

~~~promql
sum(
  rate(idp_http_requests_total{
    catalog_entity_id="svc_billing_01",
    environment="production"
  }[5m])
)
~~~

Rate được cộng qua routes/methods/status classes để phản ánh request/s; nếu metrics có thêm tenant scope, **backend vẫn phải giới hạn truy vấn theo danh tính/tenant đáng tin**. Không dùng filter do browser cung cấp làm bảo vệ tenant duy nhất.

### 7.2. Tỷ lệ lỗi 5xx trong 5 phút

~~~promql
sum(
  rate(idp_http_requests_total{
    catalog_entity_id="svc_billing_01",
    environment="production",
    status_class="5xx"
  }[5m])
)
/
clamp_min(
  sum(
    rate(idp_http_requests_total{
      catalog_entity_id="svc_billing_01",
      environment="production"
    }[5m])
  ),
  0.000001
)
~~~

Đây là tỷ lệ `5xx / all requests`, **chưa chắc chính là SLI chính thức**: SLI có thể loại health-check, traffic thử nghiệm hoặc phân biệt request bị client hủy. Khi mẫu rất thấp hoặc denominator bằng 0, dashboard cần hiển thị trạng thái phù hợp (“không đủ dữ liệu”) thay vì khẳng định chất lượng tốt/xấu.

### 7.3. p95 latency từ histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(idp_http_server_request_duration_seconds_bucket{
      catalog_entity_id="svc_billing_01",
      environment="production"
    }[5m])
  )
)
~~~

Với **classic histograms**, phép tính này cho p95 xấp xỉ dựa trên bucket boundaries. Nó không phải “giá trị đo chính xác của mọi request”, và không phù hợp nguyên xi với native histograms hoặc cách exporter đổi metric names.

Muốn p95 theo route (đã chuẩn hóa), giữ label `route` trong phép group:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(idp_http_server_request_duration_seconds_bucket{
      catalog_entity_id="svc_billing_01",
      environment="production"
    }[5m])
  )
)
~~~

**Không tính p95 toàn service bằng trung bình p95 của từng pod/route**. Cần tổng hợp buckets hợp lệ trước khi tính percentile. Label `route` phải là route template như `/invoices/{invoiceId}/pay`, không phải full URL có ID riêng.

### 7.4. Đối chiếu với lượng traffic

Nếu request rate gần 0, latency p95 có thể nhiễu hoặc không tồn tại. Dashboard nên đặt latency cạnh request volume và đánh dấu **low sample size** phù hợp. Có thể so sánh những khoảng bằng nhau trước/sau deploy, nhưng không coi tương quan với deploy là bằng chứng nguyên nhân.

## 8. Worker dashboard: không chỉ đổi tên biểu đồ

Một contract cho worker có thể định nghĩa:

~~~text
idp_worker_jobs_total{
  catalog_entity_id, environment, job_type, outcome
}

idp_worker_job_duration_seconds_bucket{
  catalog_entity_id, environment, job_type, le
}

idp_worker_queue_oldest_message_age_seconds{
  catalog_entity_id, environment, queue_name
}

idp_worker_queue_depth{
  catalog_entity_id, environment, queue_name
}
~~~

`job_type` và `queue_name` phải được giới hạn giá trị; tuyệt đối không dùng `jobId` làm metric label mặc định.

### 8.1. Panel cần có

| Panel | Ý nghĩa | Điều tra tiếp |
|---|---|---|
| Job completions/s | Tốc độ hoàn tất thật | So với incoming rate |
| Failure/retry rate | Lỗi tạm thời hay lỗi bền vững | Mở logs theo error code, attempt |
| Queue age/lag | Người dùng phải chờ bao lâu | So với concurrency, downstream |
| Processing duration p95 | Worker mất thời gian ở bước nào | Mở trace của execution |
| In-flight jobs | Số job đang chạy | Kiểm tra worker saturation |
| Dead-letter queue count | Có message cần can thiệp | Runbook và policy replay |
| Last successful completion | Worker có ngừng tạo kết quả không? | Kiểm tra schedule/health |
| Cancellation/cleanup backlog | Tài nguyên còn tác động dở dang? | Mở request workflow |

**Chọn denominator đúng:** failures/jobs attempted khác failures/jobs completed. Một job retry ba lần không nên bị đếm như ba yêu cầu của người dùng nếu dashboard muốn phản ánh tỷ lệ yêu cầu cuối cùng thất bại. Có thể hiển thị **attempt failure rate** và **request final outcome rate** thành hai panel khác nhau.

### 8.2. Ví dụ failure rate của job

~~~promql
sum(
  rate(idp_worker_jobs_total{
    catalog_entity_id="svc_worker_01",
    environment="production",
    outcome="failed"
  }[10m])
)
~~~

Đây là **failure throughput**, không phải failure ratio. Muốn tỷ lệ, phải chia cho denominator tương ứng theo định nghĩa job/attempt của schema. Dashboard cần hiển thị nhãn và đơn vị đúng, tránh gọi mọi phép đo về lỗi là “error rate”.

## 9. Liên kết dashboard với logs và distributed traces

Dashboard không nên là nơi duy nhất để điều tra. Từ một spike lỗi, developer cần có thể chuyển sang **log search đã lọc** và **trace search** của đúng service, môi trường và time range.

~~~mermaid
flowchart LR
    A["Dashboard: 5xx tăng trên billing-api / prod"] --> B["Filter: route, status class, release, time"]
    B --> C["Structured logs: error.code + trace_id"]
    B --> D["Trace search/exemplar: slow/error requests"]
    D --> E["Span của database, auth, downstream"]
    C --> F["Request/job/correlation reference"]
    E --> G["Runbook / recent deploy / owner"]
    F --> G
~~~

### 9.1. Deep link phải mang đúng ngữ cảnh

Khi bấm vào một panel, link nên truyền/giữ:

- **Service/catalog ID** và environment đã được xác minh.
- **Start/end time** tương ứng với spike đang xem.
- Route/status/error code đã được chuẩn hóa, nếu có.
- Trace ID hoặc exemplar reference khi backend hỗ trợ.
- Ngữ cảnh tenant/access control từ phiên đã xác thực, **không phải token gắn trong URL**.

Một URL có selector `service=billing-api` **không phải giấy phép xem log**. Logs và traces có thể nhạy cảm hơn metrics; backend phải phân quyền object, tenant, môi trường và dữ liệu trước khi trả nội dung.

### 9.2. Kết hợp ba tín hiệu mà không ép tất cả vào metric label

| Dữ liệu | Phù hợp lưu ở đâu? | Vì sao |
|---|---|---|
| `traceId`, `requestId`, `jobId` | Logs/traces và audit theo policy | Cardinality cao, dùng điều tra cá thể |
| `http.route` đã template hóa | Metrics, traces và logs | Cardinality có kiểm soát |
| `service.name`, environment, version | OTel resource metadata/metric selectors | Nối dữ liệu với catalog |
| Error code chuẩn hóa | Logs và metrics nếu tập giá trị hữu hạn | Giải thích nguyên nhân |
| Full URL, raw SQL, payload, token | **Không đưa trực tiếp** vào telemetry mặc định | PII/secret và chi phí |

**Trace sampling** có thể khiến một request không có trace được lưu. Dashboard không nên viết “không xảy ra” chỉ vì trace tìm không ra. Metrics và logs cần bổ sung bằng chứng; exemplars chỉ dùng khi pipeline hỗ trợ và người xem có quyền.

### 9.3. Alert và trace về sự cố cùng một nhóm người dùng?

Một trace có thể đi qua hai tenant hoặc nhiều service. Quyền xem trace phải được kiểm tra theo policy của backend. Không mở toàn bộ spans cho người biết một trace ID từ service được chia sẻ; có thể cần partial view/redaction hoặc giới hạn truy cập.

## 10. Kết nối dashboard với service catalog và owner

Service catalog là **điểm truy cập mặc định** để developer tìm dashboard sau khi dùng template.

### 10.1. Metadata catalog phục vụ dashboard

~~~yaml
# Fragment dữ liệu catalog minh họa, không phải schema của công cụ cụ thể.
service:
  id: svc_billing_01
  name: billing-api
  namespace: payments
  ownerTeamId: team-payments
  runtimeProfiles:
    - workload: http-api
      environment: production
      cluster: cluster-east-1
      dashboardProfile: http-service-v2
    - workload: worker
      environment: production
      cluster: cluster-east-1
      dashboardProfile: worker-v1
  observability:
    dashboards:
      - dashboardRef: dashboard://svc_billing_01/production/http
      - dashboardRef: dashboard://svc_billing_01/production/worker
    logsRef: logs://svc_billing_01/production
    tracesRef: traces://svc_billing_01/production
    runbookRef: docs://services/billing-api/operations
    onCallPolicyRef: oncall://teams/payments-primary
~~~

Các `Ref` là định danh logic, **không phải URL bí mật hoặc API chuẩn**. Portal có thể resolve thành deep link phù hợp với backend và quyền hiện tại. Không nhúng token, credentials hoặc raw query chứa thông tin nhạy cảm trong URL.

### 10.2. Owner nào nhận alert?

Một service có thể có product owner, budget owner, data owner và operations owner. Alert latency production nên đến **on-call có trách nhiệm vận hành**; không tự động gửi đến tất cả approvers của request cấp tài nguyên.

Khi owner đổi:

1. Catalog cập nhật bản ghi và lưu lịch sử theo policy.
2. Alert routing tìm **owner/on-call hiện hành** dựa trên service ID ổn định.
3. Dashboard không cần tạo mới chỉ vì team đổi.
4. Người xem lịch sử có thể biết owner cũ nếu được phân quyền.
5. Nếu owner không xác định, có **triage fallback** công khai và cảnh báo metadata drift; không âm thầm gán Platform Team làm owner thật.

### 10.3. Dashboard cần phản ánh dependency và deployment

Từ trang service, nên có liên kết tới:

- Resource trong catalog: PostgreSQL, queue, namespace, cluster.
- Bản deploy/release, image version, thay đổi feature flag khi có dữ liệu hợp lệ.
- Runbook và incident liên quan.
- Owner/on-call hiện tại và kênh hỗ trợ đúng loại sự cố.

Không mặc định dependency có latency tăng là **nguyên nhân duy nhất**; nó là giả thuyết để tiếp tục điều tra.

## 11. Dashboard-as-code: sản phẩm có phiên bản và kiểm thử được

Nếu mỗi developer phải tự tạo hàng chục panel bằng tay, IDP chưa thực sự cung cấp dashboard theo mặc định. **Dashboard-as-code** giúp Platform Team tạo, nâng cấp và kiểm thử những profile có thể tái sử dụng.

Một cấu hình khái niệm:

~~~yaml
# Pseudoconfiguration, không phải cú pháp Grafana/Prometheus chuẩn.
dashboardProfile:
  id: http-service-v2
  version: 2
  intendedFor:
    - http-api
    - grpc-api
  owner: platform-observability
  requires:
    - verifiedCatalogEntityId
    - environment
    - metricContractVersion
    - serviceOwner
  variables:
    catalogEntityId:
      source: serviceCatalog
      immutableInViewerScope: true
    environment:
      source: authorizedDeploymentEnvironments
    timeRange:
      default: last-1h
    route:
      source: observedRouteTemplates
      optional: true
  panels:
    - id: service-health
      title: Service health and SLO
      metricContract: idp-http-v2
    - id: request-rate
      title: Requests per second
      unit: requests_per_second
    - id: error-rate
      title: Server error ratio
      unit: ratio
    - id: latency-p95
      title: p95 server request latency
      unit: seconds
    - id: route-breakdown
      title: Slow and failing routes
    - id: dependency
      title: Dependency duration and failures
    - id: runtime
      title: Pod restarts and saturation
  links:
    - logs
    - traces
    - runbook
    - serviceCatalog
  access:
    enforceAtObservabilityBackend: true
  checks:
    - metricQueriesValid
    - requiredVariablesBound
    - noHighCardinalityLabels
    - linksAuthorized
    - unitsCorrect
~~~

**Lưu ý:** `immutableInViewerScope` và `metricQueriesValid` là các ràng buộc khái niệm. Việc đưa chúng vào YAML **không tự thực thi phân quyền hay validation**. Cần một generator/controller/backend cụ thể để hiện thực, kiểm thử và quản lý lifecycle.

### 11.1. Tách bản mẫu chuẩn với phần tùy biến

Một mô hình tốt:

- **Base dashboard** do Platform Team sở hữu, tương thích với telemetry profile chuẩn.
- **Extensions** do service team quản lý cho business metrics, dependency đặc thù hoặc runbook.
- **Generated links** do catalog và deployment mapping tạo.
- **Ownership/routing** được resolve từ nguồn quản trị, không được người xem sửa để lấy thêm dữ liệu.
- **Version pinning** giúp service chưa nâng template vẫn xem dashboard tương thích.

Không nên cho người dùng sửa trực tiếp generated base dashboard rồi làm mất khả năng cập nhật. Có thể cho phép “fork” hoặc thêm extension với ranh giới và quy trình merge rõ.

### 11.2. Dashboard version và metric contract phải đi cùng nhau

Khi nâng OTel semantic conventions hoặc exporter, metric name, histogram shape và label names có thể thay đổi. Nếu dashboard `http-service-v2` giả định metric cũ trong khi service phát tên mới, trang có thể trống.

Cần:

1. Ghi `telemetryProfileVersion` và `dashboardProfileVersion` trong catalog.
2. Contract test ở pipeline cho tên, unit, labels, histogram semantics.
3. Cho phép giai đoạn tương thích/migration của recording rules/query nếu cần.
4. Theo dõi tỷ lệ service đã nâng và số dashboard panel thiếu dữ liệu.
5. Có rollback/khôi phục khi nâng profile làm mất khả năng quan sát.

## 12. Tự cung cấp dashboard qua self-service workflow

Một action tạo service nên phát hành dashboard như một **postcondition của golden path** hoặc một bước tùy loại service có trạng thái rõ ràng.

~~~mermaid
sequenceDiagram
    participant Dev as Developer
    participant Portal as IDP Portal / API
    participant Catalog as Service catalog
    participant Deploy as Deployment pipeline
    participant Obs as Observability platform

    Dev->>Portal: Tạo service từ template
    Portal->>Catalog: Đăng ký service, owner, workload profile
    Portal->>Deploy: Tạo repo/build/deploy có telemetry defaults
    Deploy->>Obs: Đăng ký dashboard profile, query scope, links
    Obs-->>Catalog: Dashboard reference đã được tạo
    Deploy->>Obs: Synthetic telemetry kiểm thử ingest
    Obs-->>Deploy: Kiểm tra metric/log/trace theo profile
    Deploy-->>Portal: Kết quả triển khai + dashboard status
    Portal-->>Dev: Mở service catalog và dashboard
~~~

### 12.1. Không báo thành công giả khi dashboard trống

Phải quyết định **hợp đồng của action**:

- Với dịch vụ thử nghiệm đơn giản, dashboard chưa ingest dữ liệu có thể là **warning** với đường retry/điều tra.
- Với golden path production yêu cầu observability trước khi đưa vào traffic, có thể coi dashboard/telemetry smoke test là **postcondition bắt buộc** để chuyển trạng thái ready.
- Dù chọn cách nào, phải phân biệt **dashboard được tạo**, **người dùng có quyền mở**, và **dữ liệu đang đổ về**.

Không nên giữ một request chờ vô hạn chỉ vì sample trace bị sampling loại bỏ. Smoke test phải tính đến sampling profile và có tín hiệu xác minh collector/ingest độc lập.

### 12.2. Hợp đồng request/result minh họa

~~~http
POST /v1/actions/service.http.create/requests
Authorization: Bearer <access-token>
Idempotency-Key: 0fdc3910-7a62-4b38-9077-ace6c599c0c7
Content-Type: application/json

{
  "serviceName": "billing-api",
  "ownerTeamId": "team-payments",
  "environment": "staging",
  "observabilityProfile": "http-service-v2"
}
~~~

`ownerTeamId` ở đây là **lựa chọn có xác thực và phải được server đối chiếu catalog/IAM**, không phải bằng chứng quyền do client tự khẳng định. Khi request hoàn thành, API có thể trả metadata:

~~~json
{
  "requestId": "req_service_42",
  "status": "SUCCEEDED",
  "result": {
    "catalogEntityId": "svc_billing_01",
    "environment": "staging",
    "observability": {
      "dashboardRef": "dashboard://svc_billing_01/staging/http",
      "logsRef": "logs://svc_billing_01/staging",
      "tracesRef": "traces://svc_billing_01/staging",
      "dashboardCreated": true,
      "telemetrySmokeTest": "PASSED"
    }
  }
}
~~~

Kết quả chỉ là **schema minh họa**, và quyền truy cập mỗi view phải được kiểm tra lại ở backend quan sát. `dashboardCreated=true` không ngụ ý mọi actor đều được xem dữ liệu.

## 13. Tùy biến theo nhóm mà vẫn giữ guardrail nền tảng

Nhóm phát triển thường cần thêm dashboard nghiệp vụ: số payment thành công, tỷ lệ đơn hàng bị từ chối, SLA của tính hóa đơn, error budget của một workflow.

Cần phân định:

| Phần | Nền tảng cung cấp | Service team tùy biến |
|---|---|---|
| Service identity, tenant, environment | Bắt buộc từ nguồn đáng tin | Không được giả mạo |
| Common RED/USE metrics và log/trace links | Base dashboard + query conventions | Có thể chọn thêm breakdown |
| Business metrics | Library, ví dụ và label policy | Định nghĩa ý nghĩa và owner |
| SLI/SLO | Framework và templates | Quyết định objective/cửa sổ dựa trên impact |
| Alert routing | Resolver + escalation policy | Chọn action runbook, severity phù hợp |
| Dashboard layout | Bộ profile chuẩn | Extensions, panels bổ sung |
| Secrets/PII/RBAC | Nền tảng bắt buộc thực thi | Không được nới lỏng qua JSON dashboard |
| Telemetry cost budget | Hạ tầng kiểm soát | Ưu tiên tín hiệu có giá trị |

### 13.1. Business metrics cần hợp đồng rõ

Ví dụ `billing-api` muốn đo `invoice_finalization_total`. Đội phát triển phải xác định:

- Một hóa đơn được xem là “finalized” ở điểm nào?
- Khi retry có đếm lại không?
- `status` gồm những giá trị hữu hạn nào?
- Metric dùng counter hay gauge, unit là gì?
- Có đưa invoice/customer ID vào labels không? **Không nên**.
- Dữ liệu này có thể tạo alert/action nào, và ai là owner?

Nếu dashboard có biểu đồ “Số hóa đơn thành công” nhưng counter tăng mỗi lần retry, người xem sẽ nhận một thông điệp sai về nghiệp vụ.

### 13.2. Self-service customization cần quy trình an toàn

Cung cấp cơ chế “Add panel / Add SLO” qua manifest hoặc form, có review/validation:

- Query chỉ xem được tenant/service người dùng có quyền.
- Giới hạn số panels, độ nặng truy vấn, lookback và refresh interval.
- Kiểm tra labels/cardinality, chú thích unit và metric contract.
- Không đưa secret hoặc token vào query/URL.
- Có preview, diff, versioning và rollback của dashboard config.
- Từ chối query có thể đọc dữ liệu ngoài phạm vi ngay cả khi UI không hiển thị lựa chọn đó.

## 14. Dashboard theo môi trường, đặc biệt preview

Không nên mặc định mọi môi trường đều có cùng SLO, alert và retention.

| Môi trường | Ưu tiên hiển thị | Chính sách thường phù hợp |
|---|---|---|
| **Local/dev** | Debug, request/trace sample, logger hoạt động | Ít alert, retention/volume được giới hạn |
| **Staging** | Regression, so sánh release, integration failures | Dùng synthetic traffic và test profiles |
| **Production** | Người dùng bị ảnh hưởng, SLO/error budget, dependency | RBAC chặt, alert có owner/runbook, retention theo policy |
| **Preview** | Đúng PR/instance, lỗi tính năng mới, thời gian sống | Dashboard ngắn hạn, không page production mặc định |

### 14.1. Preview environment có nhiều instance

Nếu mỗi PR tạo một preview, dùng:

- `catalogEntityId` của logical service, nếu các preview thuộc cùng service.
- `environment=preview` như nhóm môi trường ổn định.
- `previewInstanceId` hoặc deployment ref để phân biệt khi drill-down.
- Context của PR/commit nếu cần điều tra, nhưng tránh biến ID động thành **metric label trên tất cả series** vì tăng cardinality.

Một preview có thể chỉ cần dashboard nhẹ với HTTP errors, deployment status, logs/traces và TTL. Nếu mỗi preview tự tạo bản sao dashboard đầy đủ không bao giờ được xóa, IDP sẽ tích lũy rác và tăng chi phí.

### 14.2. Kết thúc preview không đồng nghĩa xóa telemetry ngay

Khi preview bị thu hồi sau TTL:

1. Dừng/thu hồi workload theo lifecycle.
2. Archive hoặc expire dashboard instance theo policy, giữ lịch sử cần thiết.
3. Log/trace retention vẫn theo quy định riêng và quyền xem thích hợp.
4. Cập nhật catalog để link không còn trỏ sang tài nguyên bị xóa một cách khó hiểu.
5. Không xóa telemetry của logical service ở production chỉ vì một preview hết hạn.

## 15. Quyền xem, hiệu năng truy vấn và chi phí

Dashboard gom nhiều dữ liệu vào một view; càng tiện càng cần **phân quyền và giới hạn tải**.

### 15.1. RBAC/ABAC theo service, môi trường và loại tín hiệu

- Xác thực người dùng khi mở dashboard hoặc API của backend.
- Kiểm tra quyền với **catalog entity/tenant/environment**, không chỉ URL.
- Logs có PII, traces chứa request attributes có thể cần quyền chặt hơn metrics tổng hợp.
- Platform operator được quyền sửa template không tự động có quyền xem mọi dữ liệu production nhạy cảm.
- Alert links đưa người xem về session đã xác thực; không nhúng access token vào query string.
- Dashboard query variables từ browser là **dữ liệu không đáng tin**, backend phải cưỡng chế tenant scope.
- Khi owner/service transfer, phân quyền và alert routing phải cập nhật; không tin vào bản copy role cũ.

### 15.2. Hiệu năng dashboard cũng là UX

Một trang mở chậm vì 40 panel truy vấn 90 ngày dữ liệu độ phân giải cao sẽ bị bỏ qua lúc incident. Nên có:

- Time range mặc định phù hợp, ví dụ 1 giờ cho triage.
- Refresh interval có giới hạn; không query mỗi vài trăm mili giây.
- Recording rules/aggregation thích hợp cho những SLI được dùng thường xuyên.
- Giảm cardinality của label, đặc biệt route/user/trace IDs.
- Load theo từng vùng/level nếu backend hỗ trợ.
- Phân quyền và quota truy vấn riêng với ingest quota.
- Hiển thị tình trạng query timeout hoặc backend lỗi **khác** “0 requests”.
- Nêu rõ dữ liệu được làm mới lúc nào, để người dùng không dựa vào biểu đồ stale.

### 15.3. Truy vấn tốn kém không nên vô hạn

Một query p95 histogram phân rã theo tất cả pods, routes, versions, HTTP methods và status sẽ rất nặng. **Chọn dimensions đúng câu hỏi**, giới hạn top N hoặc drill-down thay vì vẽ mọi series trên overview. Với phép phân tích dài hạn, dùng recording rules và retention/rollup phù hợp.

## 16. Cách xử lý khi dashboard hiển thị “No Data”

“No Data” là một trạng thái **không đủ bằng chứng**, không phải kết luận service khỏe hay hỏng.

| Trường hợp | Nguyên nhân có thể | Nên kiểm tra |
|---|---|---|
| Service mới, chưa có traffic | Chưa phát request nào | Synthetic request, readiness và deploy state |
| API khỏe nhưng metrics trống | Exporter/collector/backend lỗi | Telemetry pipeline health và metric contract |
| HTTP metrics có, logs không | Stdout agent hoặc OTLP logs pipeline thiếu | Log route, RBAC, parsing |
| Logs/metrics có, traces không | Sampling/propagation/exporter | Sampling profile và collector spans |
| Chỉ staging trống | Sai environment mapping/query | OTel resource attributes, deployment target |
| Mọi panel trống sau upgrade | Metric rename/schema drift | Dashboard profile vs metric contract version |
| Người xem thấy trống, operator xem được | RBAC hoặc query scope khác | Access decision, tenant isolation |
| Một route không có data | Không có request/route label đổi | Route templating/traffic |
| Worker chỉ chạy mỗi ngày | Chọn time range quá ngắn | Lần chạy cuối, next expected run |
| Preview đã hết TTL | Workload bị xóa đúng quy trình | Lifecycle và retention |

Nên có một panel/đường dẫn **“Kiểm tra trạng thái telemetry”**: khi thấy thiếu dữ liệu, người dùng có thể biết service đã deploy chưa, có sample telemetry từ lúc nào, collector có drop không và ai chịu trách nhiệm pipeline. Không nên viết “No incidents” khi SLI không có denominator.

## 17. Kiểm thử dashboard sau khi triển khai, không chỉ validate JSON

Một dashboard-as-code hợp lệ về cú pháp có thể hoàn toàn vô dụng nếu query metric không tồn tại, quyền đọc sai hoặc version bị lệch.

### 17.1. Ma trận kiểm thử chất lượng

| Tình huống | Kết quả mong đợi | Cách xác minh |
|---|---|---|
| Tạo HTTP service từ golden path | Dashboard profile đúng, link ở catalog | Kiểm tra request result/catalog |
| Deploy staging và phát synthetic request | Panel rate/latency có dữ liệu | Query backend sau ingest |
| Trả 5xx có chủ đích | Error rate thay đổi hợp lý | So sánh số request trong test |
| Route chứa ID động | Metrics dùng route template | Không phát full URL như label |
| Deploy phiên bản mới | Deployment marker và version hợp lệ | So sánh metadata |
| SLO view trong thời gian không có traffic | Hiển thị no-data/insufficient samples | Không giả tạo 100% availability |
| Worker có backlog | Queue age/depth/processing panel cập nhật | Synthetic jobs và metrics |
| Worker retry nhiều lần | Attempt và final outcome không bị đánh đồng | Kiểm tra phép tính |
| Scheduled job không chạy trong khoảng xem | Dashboard không báo “down” vô nghĩa | Last run và expected schedule |
| Có trace sampling | Link hoạt động với trace được giữ, giải thích trace thiếu | Test sampling profile |
| Log chứa secret giả lập | Không lộ ra log/trace/dashboard URL | Leak test qua ingest/query |
| Người ngoài team có dashboard URL | Bị từ chối theo policy | Test tenant/role |
| Shared dashboard cache | Không trộn dữ liệu giữa actors | Cache authorization và key |
| Service đổi owner | Alert định tuyến owner mới | Test catalog resolver |
| Service đổi tên | Link lịch sử còn hoạt động | Alias/mapping |
| Metric name đổi trong exporter upgrade | Contract test phát hiện | Test query và migration |
| Collector bị tắt | Có cảnh báo “telemetry unavailable” | Không coi no-data là service khỏe |
| Dashboard query vượt quota | Tải được overview hoặc báo lỗi rõ | Query timeout, fallbacks |
| Preview bị xóa sau TTL | Link có lifecycle status rõ | Không mất dashboard production |
| Catalog service có cả API và worker | Chọn được hai dashboard đúng workload | Profile mapping và ownership |

### 17.2. Kiểm thử theo người dùng thật

Ngoài contract test, hãy thử kịch bản: “Sau khi deploy, p95 latency tăng và một dependency có timeout. Developer mới của team mở service catalog, tìm dashboard đúng môi trường, xác định route bị ảnh hưởng, mở log/trace rồi biết runbook nào cần theo”.

Có thể đo **thời gian hoàn thành nhiệm vụ**, số lần chuyển công cụ, số lần phải hỏi Platform Team và tỷ lệ câu trả lời đúng. Một dashboard nhanh về mặt kỹ thuật nhưng khiến người dùng chọn nhầm môi trường hoặc hiểu sai lỗi vẫn chưa đạt.

## 18. Các lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Hướng khắc phục |
|---|---|---|
| Một dashboard CPU/RAM dùng cho mọi workload | Không phản ánh trải nghiệm người dùng | Dashboard profile theo loại workload |
| Có 50 panel nhưng không có câu hỏi dẫn dắt | Khó triage | Tổng quan → phân rã → bằng chứng → hành động |
| Chỉ dùng `service.name` để lọc | Trộn tenant/env/service trùng tên | Stable catalog identity và scope |
| Dashboard profile không có version | Metric upgrade làm panel trống | Contract/version/migration tests |
| Nhận link dashboard như bằng chứng đã có telemetry | Dữ liệu thực không xuất hiện | Post-deploy ingest smoke test |
| Dùng raw URL/user ID trong metric labels | Cardinality cao, có thể rò dữ liệu | Route template và allowlist |
| Tính trung bình p95 của từng pod | Percentile sai | Aggregate histogram buckets phù hợp |
| Gọi mọi 4xx là lỗi service | Error SLI sai | Định nghĩa request hợp lệ và failures |
| Nhầm failure throughput với failure ratio | Quyết định sai về worker | Unit/denominator rõ |
| Đọc “No Data” thành “0 errors” | Không phát hiện telemetry outage | Data quality/pipeline health panel |
| Link logs/traces chứa token | Lộ quyền truy cập | AuthN/AuthZ ở backend, không URL secrets |
| Owner đổi nhưng alert gửi đội cũ | Incident không ai xử lý | Catalog owner/on-call resolver |
| Dùng logs/traces thay audit được bảo đảm | Sampling/retention làm thiếu bằng chứng | Audit riêng cho hành động nhạy cảm |
| Không có thời điểm deploy trên đồ thị | Khó tìm regression | Release markers đã xác minh |
| Mọi panel đều page | Alert fatigue | SLO/action-based alert và runbook |
| Preview tạo dashboard không cleanup | Rác cấu hình và chi phí | Lifecycle dashboard instance |
| Cho đội ứng dụng sửa base dashboard tùy ý | Drift không nâng cấp được | Base + extension và versioning |
| Không kiểm tra quyền xem sau khi tạo link | Developer bị 403, hoặc rò dữ liệu | E2E RBAC test |
| Query quá tốn kém trong incident | Dashboard bị timeout | Aggregation, time range và quota |
| Platform Team thiết kế mà không thử với developer | Không khớp công việc thật | Task-based UX tests |

## 19. Đo mức độ thành công của dashboard như một sản phẩm

Không nên chỉ đo “đã tạo bao nhiêu dashboard”. Một dashboard có thể tồn tại nhưng không ai dùng được.

| Chỉ số | Câu hỏi |
|---|---|
| % active services có dashboard đúng profile | Golden path có phủ đủ workload? |
| % dashboard có dữ liệu đúng sau deploy | Provisioning có tạo giá trị thực? |
| % deep links từ catalog mở thành công theo quyền | Người dùng truy cập được không? |
| Time-to-first-dashboard sau tạo service | Trải nghiệm self-service nhanh không? |
| Thời gian từ alert đến khi tìm được route/dependency lỗi | Dashboard có giúp triage? |
| Số lần chuyển công cụ hoặc ticket hỏi link monitoring | Có giảm cognitive load không? |
| % SLO có owner và runbook | Có hành động được không? |
| Tỷ lệ query lỗi/timeout và thời gian tải p95 | Dashboard có dùng được lúc tải cao? |
| Tỷ lệ panel No Data do metric mapping/collector lỗi | Chất lượng dữ liệu có đáng tin? |
| Chi phí query/ingest theo service và profile | Cấu hình mặc định có bền vững? |
| Tỷ lệ service tùy biến business panels có review | Extensibility có lành mạnh? |
| Sự hài lòng của nhóm phát triển với việc tự chẩn đoán | Dashboard giải quyết đúng nhu cầu? |

Dashboard usage analytics cần thu thập có chừng mực, không biến hành vi điều tra của từng nhân viên thành giám sát cá nhân không cần thiết. Mục tiêu là **cải thiện thời gian giải quyết sự cố và giảm công việc lặp lại**, không chạy theo số lượt mở biểu đồ.

## 20. Checklist thiết kế trước khi phát hành dashboard profile

Khi xuất bản profile `http-service-v2`, `worker-v1` hoặc profile mới, hãy trả lời:

1. **Persona và use case:** người dùng chính là ai, cần trả lời câu hỏi gì, làm gì sau khi xem?
2. **Workload:** HTTP, worker, batch hay preview; health và SLI được định nghĩa theo ngữ nghĩa nào?
3. **Identity:** service ID, environment, component và phiên bản lấy từ nguồn đáng tin nào?
4. **Dữ liệu:** metrics/logs/traces cần thiết có thật, đúng unit/labels và được ingest sau deploy không?
5. **Bố cục:** overview có chỉ ra tình trạng và phạm vi tác động trước khi vào chi tiết không?
6. **SLO/alerts:** objective, denominator, time windows và owner/runbook được công bố chưa?
7. **Liên kết:** deep link sang log, trace, deploy và catalog có cùng time range và scope không?
8. **Quyền:** backend có thực thi tenant/object/field-level authorization độc lập với URL/variables không?
9. **Chi phí:** query, refresh, cardinality, data retention và số panel có nằm trong ngân sách không?
10. **Vòng đời:** version dashboard/metric mapping, rename, owner transfer, upgrade và rollback có kế hoạch không?
11. **Validation:** có test No Data, synthetic telemetry, sampling, quyền, stale data và workload khác nhau không?
12. **DX:** một developer mới có thể tự tìm triệu chứng và điều tra trong thời gian mục tiêu không?

### Bài tập thực hành: thiết kế dashboard cho golden path preview

IDP cung cấp hành động **“Tạo preview environment cho pull request”**. Mỗi môi trường có một HTTP API, background worker và queue, sử dụng dữ liệu giả, TTL 48 giờ. Lập trình viên cần biết PR có lỗi mới hay không và có thể lấy log/trace khi review; đội nền tảng muốn giới hạn telemetry cost.

Hãy giải quyết các tình huống:

**A — Preview API lỗi 5xx:** dashboard phải chỉ ra request rate, error ratio, route bị ảnh hưởng, version/commit và link tới logs/traces được phân quyền; không gộp với production.

**B — Queue có nhiều message:** hiển thị queue depth **và** oldest message age, throughput/retry/failures. Không báo “chậm” chỉ dựa số message mà không xét năng lực xử lý.

**C — Preview được tạo rồi hết TTL:** dashboard có trạng thái lifecycle, không để link trỏ tới workload không còn; lịch sử logs/traces theo retention độc lập.

**D — Người ngoài nhóm có deep link:** backend không trả dữ liệu ngoài quyền, kể cả biết URL và catalog entity ID.

**E — Exporter lỗi:** panel không đánh đồng “No Data” với “zero errors”; có telemetry health view và hướng khắc phục.

Hãy đề xuất hai dashboard profiles (`preview-http` và `preview-worker`), chọn tối đa tám panel chính cho mỗi loại, viết metric/label contract, mô tả các deep links sang logs/traces, xác định owner và retention, và lập ít nhất mười test E2E trên dữ liệu ingest thật. Sau đó cho một developer chưa tham gia thiết kế dashboard thử tình huống “API chậm sau deploy” và ghi lại những chỗ họ còn phải hỏi Platform Team.

**Dashboard phù hợp với nhu cầu nhóm phát triển là một giao diện self-service có thể kiểm chứng, không phải bộ hình vẽ trang trí.** Khi IDP chọn profile theo workload, thống nhất service identity, kết nối metrics với logs/traces, gắn dashboard vào catalog và đo được hành trình triage, lập trình viên có thể tự phát hiện và điều tra vấn đề từ ngày đầu; Platform Team giảm hỗ trợ thủ công và duy trì guardrail về bảo mật, hiệu năng và chi phí.
