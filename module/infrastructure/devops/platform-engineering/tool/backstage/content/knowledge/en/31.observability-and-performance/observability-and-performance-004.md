# Theo dõi thời gian nạp catalog, render trang và hoàn tất task

> **Chương:** Quan sát và hiệu năng  
> **Học phần:** DEVOPS_BACKSTAGE — xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ. Thực hành phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn.

## Mục tiêu

Một Developer Portal chỉ có ích khi developer mở được trang, tìm thấy dữ liệu cần thiết và hoàn thành tác vụ tự phục vụ trong thời gian chấp nhận được. Đếm request hoặc số entity chưa cho biết người dùng có đang chờ catalog tải, trang render bị nghẽn hay Scaffolder task mắc ở một bước bên ngoài.

Bài học này xây dựng cách quan sát ba hành trình cốt lõi của Backstage:

1. **Nạp Software Catalog:** thời gian truy vấn và hiển thị danh sách/entity, tình trạng freshness và xử lý entity ở backend.
2. **Render trang:** thời gian từ navigation đến khi giao diện thực sự dùng được, bao gồm tài nguyên frontend, API và plugin.
3. **Hoàn tất task:** thời gian từ lúc gửi yêu cầu đến khi automation và kết quả bên ngoài được xác minh.

Sau khi hoàn thành, người học có thể:
- Định nghĩa SLI/SLO cho catalog load, page render và task completion.
- Phân biệt browser performance, backend latency, catalog processing và Scaffolder execution.
- Thiết kế event, metric và trace có correlation xuyên suốt hành trình.
- Đo p50/p90/p95, error rate, completion rate, freshness và queue time.
- Xây dashboard giúp xác định bottleneck ở frontend, backend, database hay external provider.
- Thiết lập cảnh báo dựa trên user impact và error budget.
- Kiểm thử hiệu năng bằng synthetic monitoring, load test và production telemetry.
- Tối ưu hiệu năng mà vẫn giữ ownership, permission, security và data quality.
- Tránh cardinality explosion và thu thập dữ liệu cá nhân không cần thiết.

## 1. Quan sát theo hành trình developer

Một hành trình thường đi qua nhiều thành phần:

```mermaid
flowchart LR
    U[Developer browser] --> F[Backstage frontend]
    F --> API[Backstage backend APIs]
    API --> C[Catalog service]
    API --> S[Scaffolder service]
    API --> P[Plugin integrations]
    C --> DB[(PostgreSQL)]
    C --> G[Git / Entity providers]
    S --> W[Scaffolder workers]
    W --> R[Git provider]
    W --> CI[CI/CD]
    F --> D[TechDocs]
    API --> O[Logs / Metrics / Traces]
    F --> O
```

Khi developer nói "Catalog tải chậm", nguyên nhân có thể nằm ở:
- Browser tải JavaScript bundle lớn.
- Frontend render quá nhiều entity cùng lúc.
- Catalog API query chậm.
- Database connection pool cạn.
- Catalog refresh hoặc entity processing đang backlog.
- Plugin phụ gọi upstream chậm.
- Network giữa browser và portal có latency cao.

Khi developer nói "Tạo service mất lâu", Scaffolder task có thể chỉ chạy vài phút nhưng phải chờ worker, Git provider, approval hoặc CI runner. Vì vậy, không thể chỉ đo thời gian xử lý một API request.

### 1.1. Ba nhóm thời gian phải đo riêng

| Hành trình | Bắt đầu | Kết thúc | Chỉ số chính |
|---|---|---|---|
| Catalog load | User mở catalog/list/entity page | Dữ liệu cần thiết hiển thị và dùng được | Page-to-usable, API latency, render time |
| Page render | Navigation bắt đầu | Trang đạt điều kiện usable | LCP, INP, CLS, route transition |
| Task completion | User submit task | Outcome được xác minh | End-to-end duration, queue time, step duration, completion rate |

Mỗi hành trình có nhiều lớp đo. Ví dụ Catalog page có thể render nhanh nhưng dữ liệu cũ do provider refresh thất bại. Một dashboard chỉ có page latency sẽ bỏ sót vấn đề freshness.

### 1.2. Tách trải nghiệm và sức khỏe hệ thống

- **User-facing SLI:** người dùng mất bao lâu để xem trang hoặc hoàn tất tác vụ.
- **Service SLI:** API latency, error rate, queue depth, DB saturation.
- **Data SLI:** catalog freshness, entity processing errors, owner resolution.
- **Outcome SLI:** task completion, first-pass success, verified output.

Các nhóm liên quan nhưng không thay thế nhau. Backend API có thể trả 200 nhanh trong khi frontend vẫn chậm do render hoặc JavaScript. Scaffolder API có thể nhận task nhanh nhưng task nằm trong queue quá lâu.

## 2. Định nghĩa SLI và SLO

### 2.1. Service Level Indicator

SLI là phép đo định lượng cho một thuộc tính dịch vụ. Trước khi chọn dashboard, hãy viết rõ:
- Đối tượng đo: page, API, catalog refresh hay task.
- Start/end event.
- Population/denominator.
- Loại request/task được tính.
- Cách xử lý retry, cancel và missing event.
- Percentile hoặc threshold.
- Nguồn dữ liệu và độ đầy đủ.

Ví dụ SLI:
- Tỷ lệ Catalog page usable trong 2 giây.
- p95 latency của Catalog entity API.
- Tỷ lệ entity có lần refresh thành công trong freshness window.
- Tỷ lệ Scaffolder task hoàn tất thành công.
- p90 thời gian từ submit đến verified outcome.

### 2.2. SLO mẫu

Các mục tiêu sau chỉ để minh họa cho một portal staging/production cỡ vừa. Cần lấy baseline thực tế và thống nhất với người dùng nội bộ trước khi áp dụng.

| SLI | SLO minh họa | Cửa sổ |
|---|---|---|
| Catalog list usable | 95% trong 2,5 giây | 28 ngày |
| Catalog entity API | 95% dưới 500 ms, 99% dưới 1,5 giây | 28 ngày |
| Route/page usable | 95% trong 3 giây trên cohort thiết bị được hỗ trợ | 28 ngày |
| Catalog freshness | 99% entity nguồn được refresh trong 30 phút | 28 ngày |
| Scaffolder task completion | 95% task hợp lệ hoàn tất trong 10 phút, không tính approval được khai báo riêng | 28 ngày |
| Task success | 98% task đủ điều kiện không thất bại do lỗi platform | 28 ngày |

Không copy các threshold này thành cam kết production nếu chưa có baseline. Một task tạo service có CI pipeline có thể cần lâu hơn task chỉ đăng ký Component. SLO phải được định nghĩa theo task type và complexity.

### 2.3. Error budget

Nếu SLO availability/performance là 99,5% trong một cửa sổ, phần không đạt còn lại là error budget. Với latency SLO, chỉ request vượt threshold mới tiêu thụ budget theo định nghĩa đã chọn.

Dùng error budget để:
- Xác định khi nào cần ưu tiên reliability thay vì thêm tính năng.
- Giới hạn rollout khi performance regression.
- Theo dõi ảnh hưởng của thay đổi plugin/template.
- Tránh biến SLO thành dashboard chỉ để báo cáo.

Không dùng một SLO duy nhất cho tất cả luồng. Catalog browse và service creation có tác động khác nhau.

## 3. Đo thời gian nạp Software Catalog

### 3.1. Catalog load có nhiều mốc

Đối với trang danh sách Catalog:
1. Route navigation bắt đầu.
2. Frontend bundle/component sẵn sàng.
3. Catalog API request bắt đầu.
4. API response hoàn tất.
5. Frontend parse/normalize dữ liệu.
6. Danh sách render.
7. Filter/search/sort sẵn sàng tương tác.

Đối với trang Component detail, cần đo riêng:
- Entity core metadata.
- Relations/owner lookup.
- Dependency graph.
- Plugin cards/tabs.
- TechDocs link/content nếu được tải.
- Các request bổ sung từ integrations.

Một trang có thể hiển thị phần header nhanh nhưng chờ plugin tab rất lâu. Xác định "usable" theo hành động thực tế mà người dùng cần, không chỉ theo lúc browser nhận response đầu tiên.

### 3.2. Các SLI Catalog

| Metric | Ý nghĩa | Tầng |
|---|---|---|
| catalog.page.usable.duration | Từ navigation đến danh sách/entity usable | Browser |
| catalog.api.duration | Thời gian Catalog API | Backend |
| catalog.api.error_rate | Tỷ lệ request lỗi | Backend |
| catalog.entities.visible | Số entity render trong view | Browser/UI |
| catalog.query.result_count | Số entity API trả về | Backend |
| catalog.refresh.duration | Thời gian một refresh cycle | Backend/provider |
| catalog.refresh.last_success_age | Tuổi của lần refresh thành công gần nhất | Backend |
| catalog.processing.error_count | Entity processing errors | Backend |
| catalog.owner.unresolved_ratio | Tỷ lệ owner reference không resolve | Data quality |

Các tên trên là tên metric đề xuất cho instrumentation của tổ chức, không khẳng định là tên metric built-in mặc định của mọi Backstage release. Kiểm tra plugin/version đang dùng và tự instrument khi không có metric phù hợp.

### 3.3. API latency và pagination

Catalog query có thể trả nhiều entity. Kiểm tra:
- Có pagination/limit hợp lý không?
- Frontend có yêu cầu toàn bộ catalog dù chỉ hiển thị một trang không?
- Filter có dùng đúng query parameters được hỗ trợ?
- Sort có làm query tốn kém?
- Relations có được tải lặp lại cho từng entity?
- Plugin cards có tạo N+1 API calls không?
- Database query plan có index phù hợp?

Đừng tăng page size để giảm số request nếu điều đó làm response quá lớn và browser render chậm hơn. Đo tổng page-to-usable thay vì chỉ đếm request.

### 3.4. Catalog freshness và processing

Catalog thường ingest dữ liệu từ static locations, Git providers hoặc entity providers rồi xử lý entity và relations. Refresh cycle có thể chạy bất đồng bộ.

Theo dõi:
- Refresh schedule và refresh completion.
- Provider fetch duration/error.
- Entity processing duration/error.
- Số entity pending/failed.
- Tuổi của lần refresh thành công gần nhất.
- Số entity stale hoặc không còn source.
- Owner/Group reference resolution.
- Tỷ lệ entity hợp lệ theo schema/policy.

Phân biệt:
- **Catalog page latency:** thời gian để người dùng xem dữ liệu.
- **Catalog freshness:** dữ liệu mới đến mức nào.
- **Catalog processing latency:** mất bao lâu từ lúc provider phát hiện source đến lúc entity usable.

API có thể nhanh nhưng freshness kém. Ngược lại, dữ liệu có thể mới nhưng page render chậm. Cần dashboard riêng cho cả ba.

### 3.5. Ví dụ phân rã Catalog load

Giả sử p95 page-to-usable là 4,2 giây:

| Thành phần | p95 |
|---|---:|
| Browser navigation và tải app shell | 1,1 giây |
| Catalog API | 0,8 giây |
| Entity/relations processing ở client | 0,5 giây |
| Render danh sách và filter | 1,0 giây |
| Plugin cards và các request phụ | 0,8 giây |
| **Tổng** | **4,2 giây** |

Trong ví dụ này, giảm API latency từ 0,8 xuống 0,6 giây chỉ cải thiện nhỏ. Cần profiling browser để tìm render bottleneck và kiểm tra plugin cards có tải tuần tự hay không.

## 4. Đo thời gian render trang

### 4.1. Browser performance metrics

Dùng các chỉ số web performance phổ biến:

- **LCP (Largest Contentful Paint):** thời điểm phần tử nội dung lớn nhất hiển thị.
- **INP (Interaction to Next Paint):** độ trễ phản hồi của tương tác người dùng.
- **CLS (Cumulative Layout Shift):** mức độ dịch chuyển layout không mong muốn.
- **TTFB (Time to First Byte):** thời gian tới byte đầu tiên từ server.
- **FCP (First Contentful Paint):** thời điểm nội dung đầu tiên xuất hiện.
- **Navigation/route duration:** thời gian chuyển route trong ứng dụng SPA.

LCP, INP và CLS mô tả các khía cạnh khác nhau của trải nghiệm. Một page có LCP tốt nhưng INP kém vẫn có thể khó dùng khi filter một danh sách lớn.

### 4.2. Full page load và SPA route transition

Backstage là ứng dụng web có điều hướng nội bộ. Navigation từ một URL mới và chuyển route trong SPA không giống nhau:
- Full navigation có browser navigation timing.
- SPA route transition cần instrumentation riêng tại router/route boundary.
- Một component có thể render trước khi API data đến.
- Một tab plugin có thể tải lazy khi người dùng mở.

Không dùng sự kiện window.load làm proxy duy nhất cho "page usable". Sự kiện đó có thể chờ tài nguyên không quan trọng, hoặc xảy ra trước khi dữ liệu quan trọng hiển thị.

### 4.3. Định nghĩa route usable

Ví dụ với Catalog list:
- Route đã được xác định.
- Loading state đã kết thúc.
- Danh sách hoặc empty state đã render.
- Search/filter có thể tương tác.
- Không có fatal frontend error.

Với Component detail:
- Entity identity và metadata chính đã hiển thị.
- Owner link được resolve hoặc có trạng thái lỗi rõ ràng.
- Nội dung tab mặc định dùng được.
- Plugin không thiết yếu có thể tải sau.

Ghi một performance mark khi điều kiện usable được đáp ứng. Không chờ tất cả plugin phụ hoàn tất nếu người dùng đã có thể làm việc.

### 4.4. Browser instrumentation mẫu

Ví dụ pseudocode sử dụng Performance API; cần gắn vào route/component lifecycle phù hợp của phiên bản Backstage app:

```javascript
const routeStartedAt = performance.now();

// Gọi khi dữ liệu quan trọng đã có và nội dung chính đã render.
function markCatalogUsable() {
  const duration = performance.now() - routeStartedAt;

  performance.measure("backstage.catalog.page.usable", {
    start: routeStartedAt,
    duration,
  });

  reportPerformance({
    name: "catalog.page.usable",
    durationMs: duration,
    route: "catalog",
  });
}
```

Đây là ví dụ minh họa, không phải API Backstage built-in. Trong code thực tế, tránh gửi event nhiều lần khi component rerender; dùng lifecycle/route state để đánh dấu một lần cho mỗi navigation.

### 4.5. Resource timing và bundle analysis

Theo dõi:
- JS/CSS bundle size và chunk loading.
- Font/image loading.
- API request waterfall.
- Cache hit/miss.
- Long tasks trên main thread.
- Memory growth khi chuyển route nhiều lần.
- React rerender và component count trong profiling.
- Plugin lazy-loading behavior.

Các cách cải thiện:
- Code splitting cho plugin/tab không cần ở initial route.
- Tránh render toàn bộ entity cùng lúc.
- Pagination/virtualization cho danh sách lớn.
- Giảm dependency frontend không cần thiết.
- Cache static assets với content hash.
- Tránh gọi API lặp lại khi component rerender.
- Hiển thị skeleton/partial content để user có thể bắt đầu sớm.

Không tối ưu bằng cách bỏ owner, permission hoặc relationship data cần thiết cho người dùng.

## 5. Đo thời gian hoàn tất Scaffolder task

### 5.1. Task duration không chỉ là API duration

Khi developer submit Software Template, frontend có thể nhận task ID rất nhanh. Sau đó task mới được queue và thực thi các step:
- Fetch skeleton.
- Render template values.
- Publish repository.
- Register catalog entity.
- Trigger CI/CD.
- Chờ pipeline.
- Build/publish TechDocs.

API submit có thể chỉ mất 200 ms, trong khi end-to-end task mất 8 phút. Cần đo task lifecycle chứ không chỉ đo endpoint tạo task.

### 5.2. Task lifecycle

```mermaid
stateDiagram-v2
    [*] --> Submitted
    Submitted --> Queued
    Queued --> Running
    Running --> WaitingExternal
    WaitingExternal --> Running
    Running --> Completed
    Running --> Failed
    Submitted --> Cancelled
    Queued --> Cancelled
    Running --> Cancelled
    Completed --> OutcomeVerified
```

Các state cần phân biệt:
- Submitted: user gửi yêu cầu.
- Queued: task chờ worker hoặc concurrency slot.
- Running: backend đang thực thi.
- WaitingExternal: chờ Git provider, approval hoặc CI.
- Completed: các Scaffolder steps kết thúc.
- Failed/Cancelled: task kết thúc không thành công hoặc bị hủy.
- OutcomeVerified: kết quả bên ngoài đạt điều kiện đã định nghĩa.

Không phải mọi phiên bản hoặc task store của Backstage có sẵn state WaitingExternal hoặc OutcomeVerified. Có thể cần event riêng trong instrumentation layer. Hãy map state từ dữ liệu thật, không gán nhãn giả vào status built-in.

### 5.3. Task SLI

Đo:
- Submit API latency.
- Submit-to-queue duration.
- Queue wait duration.
- Worker execution duration.
- Per-step duration.
- External provider wait duration.
- Total elapsed time.
- Success/failure/cancel rate.
- Retry count.
- Outcome verification duration.

Công thức:

\[
T_{task} = t_{outcome\_verified} - t_{submitted}
\]

\[
T_{queue} = t_{started} - t_{queued}
\]

\[
T_{execution} = \sum_i (t_{step\_end_i} - t_{step\_start_i})
\]

Nếu không có outcome verification event, báo cáo Scaffolder execution time riêng. Không đổi tên nó thành service-ready duration.

### 5.4. Ví dụ phân rã task

Một task create-service mất 7 phút 40 giây:

| Giai đoạn | Thời gian |
|---|---:|
| Submit API | 0,2 giây |
| Queue wait | 1 phút 30 giây |
| Fetch/render skeleton | 20 giây |
| Publish Git repository | 35 giây |
| Catalog registration/processing | 45 giây |
| CI queue + first build | 3 phút 40 giây |
| Outcome verification | 10 giây |
| **Tổng xấp xỉ** | **7 phút 40 giây** |

Bottleneck lớn nhất là CI queue + build, không phải Scaffolder API. Nếu chỉ nhìn request latency, platform team có thể kết luận task đang nhanh dù developer vẫn chờ gần 8 phút.

### 5.5. Task outcome

Định nghĩa theo task type. Ví dụ create-service:
- Repository tồn tại và branch mặc định có nội dung.
- catalog-info.yaml parse được.
- Component được đăng ký.
- Owner reference resolve.
- Pipeline đầu tiên đạt điều kiện đã chọn.
- TechDocs có thể đọc nếu thuộc contract.

Task completed và task outcome verified có thể là hai mốc khác nhau. Nếu pipeline được kích hoạt bất đồng bộ sau khi Scaffolder hoàn tất, ghi nhận outcome khi CI xác nhận.

## 6. Thiết kế telemetry: metrics, logs và traces

### 6.1. Ba tín hiệu bổ sung cho nhau

| Signal | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Metrics | Vấn đề xảy ra bao nhiêu và kéo dài thế nào? | p95 API latency, task failure rate |
| Logs | Điều gì đã xảy ra trong một lần cụ thể? | Provider timeout, invalid entity |
| Traces | Thời gian nằm ở đâu trong một request/task? | Backend → database → Git provider |

Dùng metrics cho dashboard/alert, logs cho điều tra chi tiết và traces để phân rã latency qua nhiều service. Không cố nhét mọi thông tin vào metric labels.

### 6.2. Metric naming

Đặt tên thống nhất và ghi unit:
- backstage_catalog_api_duration_seconds — histogram.
- backstage_catalog_refresh_duration_seconds — histogram.
- backstage_catalog_refresh_total — counter theo outcome.
- backstage_catalog_entities_processed_total — counter theo result.
- backstage_page_usable_duration_seconds — histogram từ browser telemetry.
- backstage_frontend_web_vital — histogram hoặc metric riêng theo vital.
- backstage_scaffolder_task_duration_seconds — histogram.
- backstage_scaffolder_task_total — counter theo task type/outcome.
- backstage_scaffolder_queue_wait_seconds — histogram.
- backstage_plugin_request_duration_seconds — histogram theo plugin/upstream.

Đây là convention đề xuất. Trước khi dùng, kiểm tra metric namespace hiện tại để tránh trùng tên và bảo đảm unit nhất quán.

### 6.3. Cardinality

Không dùng các giá trị có thể gần như duy nhất cho mỗi request/task làm metric label:
- User ID/email.
- Task ID.
- Repository URL đầy đủ.
- Entity name nếu catalog có hàng chục nghìn entity.
- Trace ID.
- Raw error message.

Dùng label có tập giá trị giới hạn:
- task_type: create_service, register_component, publish_docs.
- outcome: success, failure, cancelled.
- stage: queue, fetch, publish, register, verify.
- environment: staging, production.
- plugin: kubernetes, github, techdocs.
- status_class: 2xx, 4xx, 5xx.

ID chi tiết phù hợp với logs/traces có retention và access control, không phù hợp làm label cho mọi time series.

### 6.4. Trace context và correlation

Một hành trình có thể tạo nhiều request và background job. Ghi correlation:
- Browser navigation/session trace khi privacy policy cho phép.
- Backend request trace ID.
- Catalog refresh/provider run ID.
- Scaffolder task ID.
- Step ID.
- Git provider request ID nếu được trả về.
- CI pipeline run ID.
- TechDocs build ID.
- Release ID.

Không phải mọi external provider đều truyền được W3C trace context. Khi không thể propagate trace context, lưu correlation mapping trong structured logs hoặc event store.

### 6.5. Structured logs

Ví dụ log không chứa PII/secret:

```json
{
  "timestamp": "2026-12-01T04:15:00Z",
  "level": "info",
  "event": "scaffolder.step.completed",
  "environment": "staging",
  "task_id": "task-7f31",
  "task_type": "create_service",
  "step_id": "publish",
  "duration_ms": 842,
  "outcome": "success",
  "release_id": "portal-2026.12.0",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Task ID và trace ID ở đây là dữ liệu giả lập. Nếu ID có thể liên kết tới người dùng, áp dụng access control, retention và pseudonymization phù hợp.

## 7. Instrumentation theo từng lớp Backstage

### 7.1. Frontend

Ghi:
- Route navigation start/end.
- Page usable duration.
- Web Vitals.
- API request duration/error.
- JavaScript exception.
- Long task/interaction delay nếu thu thập.
- Plugin panel load duration.

Gửi event qua endpoint telemetry có authentication/rate limit. Sampling có thể áp dụng cho RUM; các error quan trọng cần được giữ với tỷ lệ cao hơn. Không gửi nội dung form, access token hoặc query string có dữ liệu nhạy cảm.

### 7.2. Backend

Theo dõi RED:
- Rate: request rate theo route/API group.
- Errors: 4xx/5xx và exception rate.
- Duration: latency distribution.

Theo dõi thêm:
- CPU/memory.
- Node.js event loop delay.
- Heap/GC pressure.
- Database connection pool usage.
- Query duration và timeout.
- Worker/queue depth.
- External request latency.
- Retry/backoff.
- Process restarts.

Không alert trên mọi 4xx nếu đó là validation/authorization expected. Phân biệt client error, platform error và dependency failure.

### 7.3. Catalog

Theo dõi:
- Provider fetch duration và failure.
- Refresh cycle duration.
- Entity processing duration.
- Entity count theo kind như inventory metric.
- Processing error count.
- Stale entity count.
- Owner resolution failures.
- Relation processing.
- Catalog API latency/error.
- Database read/write latency.

Entity count là context để hiểu tải, không phải SLO chính. Nếu entity count tăng gấp đôi, cần kiểm tra query latency và frontend rendering có tăng tương ứng không.

### 7.4. Scaffolder

Theo dõi:
- Task submissions.
- Queue depth/oldest queued age.
- Task started/completed/failed/cancelled.
- Step duration và retry.
- Action/provider latency.
- Worker concurrency.
- Task outcome verification.
- Manual intervention nếu có event được định nghĩa.

Task type/step name nên là label có allowlist. Không lấy tên do user nhập làm label.

### 7.5. Plugin integrations

Mỗi plugin cần:
- Upstream request rate/error/duration.
- Timeout và retry count.
- Cache hit ratio nếu có cache.
- Credential/auth failure.
- Rate-limit response.
- Dependency availability.
- UI panel load time.

Một plugin upstream chậm không nên làm chậm toàn bộ trang nếu không phải nội dung thiết yếu. Dùng lazy loading, timeout, circuit breaker hoặc graceful degradation phù hợp.

## 8. Dashboard cho ba hành trình

### 8.1. Catalog dashboard

Panel đề xuất:
- Catalog list page-to-usable p50/p90/p95.
- Catalog API p50/p95/p99.
- API error rate.
- Result count/page size.
- Provider refresh duration.
- Age of last successful refresh.
- Entity processing errors.
- Owner unresolved ratio.
- Database pool/latency.

### 8.2. Page performance dashboard

- LCP/INP/CLS theo route và device cohort.
- SPA route transition p50/p90.
- Page usable duration.
- JS error rate.
- Long task count.
- Bundle/resource load time.
- API waterfall/slow endpoint.
- Plugin panel load duration.
- Browser/device/network cohort sample count.

### 8.3. Scaffolder dashboard

- Task submissions/completions/failures/cancellations.
- End-to-end task duration theo task type.
- Queue wait p50/p90.
- Per-step duration.
- Oldest queued task.
- External provider latency.
- First-pass success.
- Outcome verification rate.
- Task overdue/unresolved count.

### 8.4. Dashboard có drill-down

Mọi dashboard nên cho phép drill-down theo:
- Environment.
- Release version.
- Route/API group.
- Task type/template version.
- Plugin/upstream.
- Region/cluster nếu liên quan.
- Thời gian.

Chỉ hiển thị ID chi tiết khi người xem có quyền. Dùng dashboard aggregate cho nhóm rộng và logs/traces có access control cho điều tra.

## 9. Alerting theo user impact

### 9.1. Alert cần actionable

Một alert tốt trả lời:
- Hành trình nào bị ảnh hưởng?
- Mức độ ảnh hưởng bao nhiêu?
- Bắt đầu từ khi nào?
- Có release/config change gần đây không?
- Người nhận cần làm gì?
- Dashboard/runbook nào liên quan?

Ví dụ alert:
- Catalog list p95 vượt SLO trong 10 phút và sample đủ.
- Catalog refresh không thành công liên tiếp, freshness vượt threshold.
- Scaffolder queue oldest age vượt 5 phút.
- Task failure rate tăng gấp đôi baseline và vượt mức tối thiểu về sample.
- LCP p75 tăng sau release mới.
- Plugin upstream timeout vượt ngưỡng nhưng portal core vẫn healthy.

Các ngưỡng chỉ minh họa. Alert phải tránh noisy notifications do sample nhỏ hoặc traffic thấp.

### 9.2. Multi-window burn rate

Với SLO có error budget, có thể dùng burn-rate alert:
- Cửa sổ ngắn để phát hiện sự cố nghiêm trọng.
- Cửa sổ dài để phát hiện suy giảm kéo dài.
- Điều kiện sample/traffic tối thiểu.
- Severity và owner rõ.

Không dùng một threshold latency cho mọi route. Catalog list, Component detail và admin page có tải khác nhau.

### 9.3. Phân biệt alert và dashboard

Dashboard cho phân tích xu hướng. Alert cho tình huống cần hành động. Không tạo alert cho mọi metric chỉ vì có thể đo. Một cảnh báo không có owner/runbook thường chỉ tạo tiếng ồn.

## 10. Chẩn đoán bottleneck

### 10.1. Catalog page chậm

Bắt đầu từ trace hoặc waterfall:
1. Kiểm tra browser navigation và LCP.
2. Xem bundle download/parse và long tasks.
3. Xác định API request chậm.
4. Mở backend trace để xem database/provider/plugin span.
5. Kiểm tra payload size và pagination.
6. So sánh cùng route ở release trước.
7. Xác định lỗi xuất hiện ở mọi user hay chỉ cohort cụ thể.

### 10.2. Catalog freshness kém nhưng page nhanh

Kiểm tra:
- Provider schedule.
- Git API rate limit.
- Provider fetch errors.
- Entity processor exceptions.
- Database write contention.
- Refresh concurrency.
- Source locations không truy cập được.
- Retry/backoff và oldest pending refresh.

Không tăng refresh frequency ngay nếu upstream đang rate-limited; điều đó có thể làm tình hình tệ hơn.

### 10.3. Page render chậm nhưng API nhanh

Kiểm tra:
- Bundle size.
- Main-thread blocking.
- React rerender.
- Component tree quá lớn.
- Render toàn bộ entity không pagination.
- Nhiều plugin panels khởi chạy đồng thời.
- Image/font/resource blocking.
- Browser memory và device class.

Dùng browser profiler và RUM để tìm bottleneck thực tế thay vì chỉ tăng backend replicas.

### 10.4. Scaffolder task chậm

Phân rã:
- Queue wait cao: thiếu worker/concurrency hoặc giới hạn provider.
- Fetch step cao: source repository/network.
- Publish step cao: Git provider latency/rate limit.
- Catalog register cao: entity ingestion/processing.
- CI step cao: runner queue hoặc build.
- TechDocs step cao: builder/publisher.
- Retry cao: transient error hoặc idempotency issue.

Tối ưu stage lớn nhất trước. Không tăng concurrency vô hạn nếu Git provider, CI runner hoặc database là bottleneck.

## 11. Ví dụ PromQL và truy vấn phân tích

Các metric dưới đây là tên đề xuất. Cần tạo instrumentation tương ứng hoặc ánh xạ sang metric thực tế của hệ thống.

### 11.1. p95 Catalog API latency

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(backstage_catalog_api_duration_seconds_bucket[5m])
  )
)
```

Dùng label route có tập giá trị giới hạn như entity_list/entity_by_ref. Không gắn entity name hoặc URL đầy đủ làm label.

### 11.2. Catalog API error ratio

```promql
sum(rate(backstage_catalog_api_requests_total{outcome="error"}[5m]))
/
sum(rate(backstage_catalog_api_requests_total[5m]))
```

Khi traffic bằng 0, query có thể không trả series. Dashboard cần thể hiện no data riêng, không tự diễn giải thành error rate bằng 0.

### 11.3. Scaffolder task p90

```promql
histogram_quantile(
  0.90,
  sum by (le, task_type) (
    rate(backstage_scaffolder_task_duration_seconds_bucket[15m])
  )
)
```

Metric duration cần có định nghĩa rõ: execution duration hay submit-to-verified-outcome. Dùng tên/metric riêng cho hai loại nếu khác nhau.

### 11.4. Queue depth và oldest age

Queue depth là số task đang chờ. Oldest age cho biết task cũ nhất đã chờ bao lâu. Hai metric bổ sung cho nhau:
- Depth cao trong vài giây có thể bình thường khi burst.
- Oldest age tăng liên tục cho thấy backlog chưa được xử lý.

### 11.5. Catalog freshness

Có thể xuất gauge cho timestamp lần refresh thành công cuối cùng rồi tính age:

```promql
time() - backstage_catalog_last_success_timestamp_seconds
```

Metric timestamp phải được cập nhật đúng khi refresh thành công. Không cập nhật timestamp khi chỉ bắt đầu refresh hoặc khi refresh thất bại.

## 12. Performance testing

### 12.1. Baseline

Trước khi tối ưu:
- Chọn các route đại diện.
- Chọn catalog size và entity mix.
- Ghi browser/device/network profile.
- Ghi backend replica/resource.
- Ghi database size/connection pool.
- Ghi plugin integrations đang bật.
- Đo p50/p90/p95 và error rate.
- Lưu release/config revision.

Không so sánh hai lần test nếu một lần có 1.000 entity và lần kia có 100.000 entity mà không phân tích khác biệt.

### 12.2. Synthetic checks

Tạo hành trình định kỳ:
- Mở Catalog list.
- Tìm một Component đã biết.
- Mở Component detail.
- Mở TechDocs.
- Chạy task an toàn trong sandbox nếu policy cho phép.
- Xác minh outcome và cleanup tài nguyên test.

Synthetic check phải dùng account test, dữ liệu giả lập và không tạo side effect production. Tách synthetic traffic khỏi user traffic trong metric.

### 12.3. Load test

Kịch bản:
- Concurrent users mở Catalog.
- Search/filter nhiều entity.
- Mở Component detail có nhiều relations/plugin panels.
- Catalog refresh trong khi có user traffic.
- Nhiều Scaffolder task submit cùng lúc.
- Git provider rate limiting.
- CI runner queue tăng.
- Database connection pool gần giới hạn.

Đo:
- Latency distribution.
- Error rate.
- Queue depth.
- CPU/memory/event loop.
- DB pool and query latency.
- External dependency latency.
- Frontend Web Vitals.

Không chỉ test happy path. Tạo controlled dependency delay để xem portal có graceful degradation hay không.

### 12.4. Performance budget

Đặt budget theo route/task:
- Bundle size tối đa.
- LCP/INP target.
- Catalog API p95.
- Page-to-usable p95.
- Task queue wait p90.
- End-to-end completion p90.
- Error rate.
- Freshness lag.

Mỗi budget cần owner và quy trình xử lý khi vượt. Budget không nên ép team bỏ security/quality gate để đạt tốc độ.

## 13. Tối ưu hiệu năng theo nguyên nhân

### 13.1. Frontend

- Lazy load plugin panels không thiết yếu.
- Code split theo route.
- Pagination/virtualization cho danh sách dài.
- Giảm rerender không cần thiết.
- Cache static assets bằng content hash.
- Tránh API calls trùng lặp.
- Giữ empty/loading/error state rõ ràng.
- Render nội dung quan trọng trước, nội dung phụ sau.

### 13.2. Catalog và backend

- Tối ưu query/filter/pagination.
- Kiểm tra DB query plan và index.
- Giới hạn payload/relations không cần thiết.
- Điều chỉnh provider refresh concurrency có kiểm soát.
- Theo dõi processor failures và retry.
- Cache dữ liệu đọc an toàn, có invalidation.
- Giảm N+1 calls giữa entity và plugin data.
- Đặt timeout cho external integrations.

### 13.3. Scaffolder

- Giảm bước tuần tự không cần thiết.
- Cache skeleton/dependency khi an toàn.
- Đặt worker concurrency theo năng lực provider.
- Dùng retry có backoff và idempotency.
- Chạy CI/TechDocs bất đồng bộ nếu task contract cho phép.
- Hiển thị tiến độ và step đang chờ.
- Không đánh dấu task outcome thành công trước khi điều kiện hoàn tất được xác minh.

### 13.4. Plugin integration

- Lazy load panel.
- Timeout riêng cho từng upstream.
- Circuit breaker/graceful degradation.
- Cache read-only data với TTL phù hợp.
- Giới hạn retry để tránh retry storm.
- Hiển thị trạng thái stale/unavailable rõ ràng.
- Không để plugin phụ chặn Catalog core.

## 14. Security, privacy và độ tin cậy của telemetry

Telemetry cũng là dữ liệu cần bảo vệ:
- Không gửi access token, cookie, Authorization header hoặc secret.
- Tránh thu thập nội dung form và input tự do.
- Không đưa email/user ID vào metric labels.
- Pseudonymize actor nếu cần phân tích task.
- Hạn chế quyền xem traces/logs có correlation ID.
- Đặt retention theo mục đích và quy định.
- Bảo vệ endpoint nhận RUM event khỏi abuse.
- Giới hạn payload, rate và schema.
- Scrub query strings hoặc URL path chứa dữ liệu nhạy cảm.
- Ghi audit cho export dữ liệu analytics.

Không log toàn bộ request body của Scaffolder. Template input có thể chứa repository name, project information hoặc dữ liệu nội bộ.

### 14.1. Sampling

- Metrics aggregate thường thu thập liên tục.
- Traces có thể sample theo head/tail policy.
- Error traces và slow traces có thể cần giữ tỷ lệ cao hơn.
- RUM có thể sampling theo cohort nhưng cần sample count hiển thị.
- Synthetic events phải được đánh dấu riêng.

Sampling không được làm mất hoàn toàn các failure hiếm nhưng nghiêm trọng. Xác định policy và kiểm tra bias.

### 14.2. Data quality

Kiểm tra:
- Start/end event bị thiếu.
- Duplicate event.
- Out-of-order event.
- Clock skew.
- Histogram bucket/unit mismatch.
- Missing labels.
- Sample size thấp.
- Telemetry pipeline lag.
- Dashboard no-data handling.

Missing telemetry không đồng nghĩa page nhanh hoặc task thành công. Dashboard cần phân biệt zero, no data và query error.

## 15. Runbook xử lý chậm

### 15.1. Catalog page latency tăng

1. Xác định route, cohort, release và thời điểm bắt đầu.
2. Kiểm tra LCP/page-to-usable.
3. Xác định API hoặc plugin panel chậm nhất.
4. Mở trace backend và kiểm tra DB/provider.
5. Kiểm tra payload size và entity count.
6. So sánh release/config trước.
7. Nếu regression do release, pause rollout hoặc rollback theo compatibility policy.
8. Ghi evidence và cập nhật owner.

### 15.2. Catalog freshness vượt ngưỡng

1. Kiểm tra last successful refresh.
2. Xem provider error/rate limit.
3. Kiểm tra entity processing failures.
4. Kiểm tra database saturation.
5. Xác định source/location lỗi.
6. Điều chỉnh concurrency/backoff nếu phù hợp.
7. Re-run refresh có kiểm soát.
8. Xác minh entity và owner references sau refresh.

### 15.3. Scaffolder queue backlog

1. Kiểm tra queue depth và oldest queued age.
2. Kiểm tra worker availability/concurrency.
3. Xác định task type/step đang chiếm worker.
4. Kiểm tra Git provider/CI rate limits.
5. Pause template hoặc action lỗi nếu tạo retry storm.
6. Tăng worker có kiểm soát nếu downstream đủ capacity.
7. Theo dõi oldest age giảm và completion rate phục hồi.
8. Xác minh task không bị chạy lặp hoặc tạo duplicate resources.

### 15.4. Plugin làm chậm portal

1. Xác định panel/upstream cụ thể.
2. Kiểm tra timeout, retries và cache.
3. Tạm disable integration theo feature flag/config nếu policy cho phép.
4. Xác minh Catalog core và login vẫn hoạt động.
5. Điều tra upstream và quyền truy cập.
6. Chỉ bật lại sau khi health và latency đạt ngưỡng.

## 16. Bài tập thực hành

### Bài 1 — Đo Catalog page-to-usable

- Chọn một Catalog route.
- Định nghĩa usable state.
- Instrument navigation start và usable mark.
- Thu thập p50/p90/p95 trong staging.
- So sánh với Catalog API duration.
- Xác định browser hay backend là bottleneck.

**Đầu ra:** SLI definition, dashboard panel và một trace/profile minh họa.

### Bài 2 — Tách Catalog latency và freshness

- Ghi Catalog API duration.
- Ghi provider refresh duration và last success timestamp.
- Tạo tình huống provider chậm hoặc lỗi trong staging.
- Xác minh page vẫn có thể load nhanh nhưng freshness alert kích hoạt.
- Khôi phục provider và kiểm tra freshness trở lại bình thường.

**Đầu ra:** Hai SLI độc lập và runbook provider failure.

### Bài 3 — Phân rã Scaffolder task

- Chọn template create-service.
- Ghi submit, queue, step start/end và outcome verification.
- Tạo controlled delay ở Git provider hoặc CI sandbox.
- Xác định stage chiếm nhiều thời gian nhất.
- Kiểm tra task failure/retry và duplicate protection.

**Đầu ra:** Task waterfall, p90 duration và đề xuất tối ưu.

### Bài 4 — Tìm nguyên nhân page render chậm

- Dùng browser performance profiler.
- Kiểm tra bundle/resource timing và long tasks.
- Mở trang Component có nhiều plugin panels.
- Lazy load một panel không thiết yếu trong branch thử nghiệm.
- So sánh LCP/INP/page-to-usable trước và sau.
- Kiểm tra chức năng và permission không bị thay đổi.

**Đầu ra:** Profile evidence, performance budget và kết quả so sánh.

### Bài 5 — Alert và runbook

- Đặt SLO cho Catalog API hoặc task queue.
- Tạo alert khi p95/oldest age vượt ngưỡng trong cửa sổ đủ sample.
- Gắn dashboard và runbook.
- Inject dependency delay trong staging.
- Kiểm tra alert có đúng owner, actionable và tự clear khi phục hồi.

**Đầu ra:** Alert rule, test evidence và runbook.

## 17. Tiêu chí nghiệm thu

Bài thực hành đạt khi:
- Catalog page-to-usable được đo độc lập với Catalog API latency.
- Catalog freshness và processing failures có SLI riêng.
- Browser page render có LCP/INP/CLS hoặc metric tương đương phù hợp.
- Scaffolder có queue wait, execution, per-step và end-to-end outcome duration.
- Metrics có unit và label cardinality được kiểm soát.
- Logs/traces có correlation nhưng không chứa secret/PII không cần thiết.
- Dashboard có sample count, no-data handling và cohort.
- Alert gắn với user impact, owner và runbook.
- Synthetic/load test bao phủ dependency chậm và failure.
- Tối ưu được kiểm chứng bằng before/after và quality guardrails.
- Portal vẫn bảo vệ authentication, authorization và owner metadata khi tối ưu.

## 18. Những sai lầm thường gặp

1. **Chỉ đo API latency.** Browser render hoặc plugin có thể chậm; đo page-to-usable.
2. **Dùng window.load làm page usable.** SPA có thể dùng được trước/sau sự kiện này; định nghĩa route usable.
3. **Gộp Catalog freshness với page latency.** Dữ liệu cũ có thể tải rất nhanh; đo freshness riêng.
4. **Coi số entity là performance metric.** Entity count chỉ là tải/context; đo latency và outcome.
5. **Coi Scaffolder submit API nhanh là task nhanh.** Queue/steps/CI có thể chờ lâu; đo end-to-end.
6. **Không phân rã step duration.** Không biết bottleneck ở đâu; ghi span/event theo stage.
7. **Đo task completed thay vì outcome verified.** Repository hoặc pipeline có thể chưa dùng được; định nghĩa outcome theo task type.
8. **Chỉ xem mean.** Tail latency bị che; dùng p50/p90/p95.
9. **Tăng worker không kiểm tra downstream.** Git/CI/database có thể quá tải; scale theo bottleneck.
10. **Refresh Catalog quá dày khi provider bị rate limit.** Tạo retry storm; điều chỉnh backoff/concurrency.
11. **Render toàn bộ entity.** Browser main thread nghẽn; pagination hoặc virtualization.
12. **Để plugin phụ chặn trang chính.** Upstream chậm làm toàn portal chậm; lazy load và graceful degradation.
13. **Đặt task ID/user ID làm metric label.** Cardinality tăng nhanh; dùng logs/traces cho ID.
14. **Alert trên no data như zero.** Telemetry mất bị hiểu là khỏe; phân biệt no data/query error.
15. **Alert trên mọi 4xx.** Validation/permission expected tạo noise; phân loại lỗi.
16. **Không kiểm thử dependency outage.** Happy path không phản ánh resilience; fault-inject trong staging.
17. **Sampling làm mất slow/error trace.** Khó điều tra lỗi hiếm; áp policy giữ error/slow traces phù hợp.
18. **Log request body và token.** Có thể lộ secret hoặc dữ liệu nội bộ; scrub và chỉ log metadata cần thiết.
19. **Tối ưu tốc độ bằng cách bỏ permission/owner validation.** Gây rủi ro governance; giữ quality/security guardrails.
20. **Không ghi release/config revision.** Không liên kết regression với thay đổi; gắn release ID vào telemetry.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao cần đo Catalog page-to-usable ngoài Catalog API latency?

*Gợi ý trả lời:* API chỉ đo backend response. Browser còn tải bundle, parse, render, xử lý relations và plugin panels trước khi người dùng thao tác được.

**Câu 2.** Catalog page tải nhanh nhưng dữ liệu cũ. Metric nào phát hiện được?

*Gợi ý trả lời:* Catalog freshness, last successful refresh age, provider fetch/processing duration và stale entity ratio.

**Câu 3.** LCP và INP phản ánh hai khía cạnh nào?

*Gợi ý trả lời:* LCP phản ánh thời điểm nội dung chính lớn xuất hiện; INP phản ánh độ trễ phản hồi tương tác trong suốt trải nghiệm.

**Câu 4.** Vì sao Scaffolder submit latency không đại diện task completion time?

*Gợi ý trả lời:* Submit chỉ tạo task. Task còn queue, thực thi steps, chờ Git/CI và cần xác minh outcome.

**Câu 5.** Khi nào nên dùng metric, log và trace?

*Gợi ý trả lời:* Metric theo dõi xu hướng/alert; log giải thích sự kiện cụ thể; trace phân rã latency qua các thành phần.

**Câu 6.** Vì sao không dùng task ID làm metric label?

*Gợi ý trả lời:* Mỗi task ID tạo một time series mới, làm cardinality và chi phí lưu trữ tăng mạnh. Dùng ID trong log/trace.

**Câu 7.** Queue depth và oldest queued age khác nhau thế nào?

*Gợi ý trả lời:* Depth là số task chờ; oldest age là thời gian task chờ lâu nhất. Cần cả hai để phân biệt burst ngắn với backlog kéo dài.

**Câu 8.** Vì sao phải đo outcome verified sau khi Scaffolder báo completed?

*Gợi ý trả lời:* Automation có thể kết thúc trước khi repository, catalog owner, CI hoặc TechDocs đạt trạng thái sử dụng được.

**Câu 9.** Khi plugin upstream chậm, nên làm gì để giữ portal usable?

*Gợi ý trả lời:* Đo riêng plugin, đặt timeout, lazy load, cache phù hợp hoặc graceful degradation để plugin phụ không chặn Catalog core.

**Câu 10.** Điều kiện nào giúp một alert hiệu quả?

*Gợi ý trả lời:* Alert phản ánh user impact, có sample phù hợp, owner, severity, dashboard và runbook hành động.

## Kết luận

Để biết Backstage có hoạt động tốt với developer hay không, cần đo trọn hành trình: Catalog có tải và đủ mới không, trang có render tới trạng thái usable không, và task có hoàn tất với outcome được xác minh không.

Hãy tách browser metrics khỏi backend API, Catalog freshness khỏi page latency, Scaffolder execution khỏi end-to-end completion. Kết hợp metrics, logs và traces có correlation; xây dashboard theo từng hành trình; đặt alert dựa trên user impact; kiểm thử cả dependency chậm và failure. Mọi tối ưu phải được xác minh bằng số liệu trước/sau trong khi giữ nguyên bảo mật, quyền truy cập và chất lượng metadata.

