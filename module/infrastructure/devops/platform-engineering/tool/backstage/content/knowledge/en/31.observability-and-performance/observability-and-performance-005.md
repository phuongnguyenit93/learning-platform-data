# Giám sát lỗi discovery, processing, indexing và xuất bản tài liệu

Backstage portal có nhiều pipeline chạy độc lập nhưng liên kết với nhau. Software Catalog phải tìm được nguồn metadata, đọc descriptor, xử lý entity và tạo quan hệ; Search phải thu thập nội dung từ các collator rồi cập nhật index; TechDocs phải tìm tài liệu, build site và publish output để người dùng đọc được. Một trang portal vẫn có thể tải bình thường trong khi một trong các pipeline này đã ngừng hoạt động. Ví dụ, catalog có thể hiển thị dữ liệu cũ, entity mới không được ingest, kết quả tìm kiếm thiếu component hoặc TechDocs build thành công nhưng tài liệu không xuất hiện trong trang entity.

Để vận hành đáng tin cậy, cần quan sát từng giai đoạn thay vì chỉ kiểm tra HTTP health của backend. Bài học này hướng dẫn xác định luồng dữ liệu, thiết kế SLI/SLO, thu thập logs/metrics/traces, phân biệt lỗi discovery, processing, indexing và publishing, sau đó khoanh vùng theo thời gian và entity/release cụ thể. Các ví dụ dùng Backstage chạy trong Kubernetes hoặc container; metric name minh họa là metric do tổ chức instrument, không phải tên metric mặc định được bảo đảm có trong mọi phiên bản Backstage.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả pipeline từ Catalog location/provider tới entity processing, stitching và database.
2. Phân biệt discovery failure, descriptor validation, processor failure, stitching issue và stale entity.
3. Theo dõi Search collator, indexing schedule, indexing errors và freshness của kết quả.
4. Phân biệt TechDocs build failure với publish/storage/read failure.
5. Thiết kế metrics, structured logs và trace context để nối các pipeline.
6. Đặt SLI/SLO theo freshness, success rate, duration và user-visible availability.
7. Dùng dashboard và alert để phát hiện lỗi trước khi developer báo sự cố.
8. Chẩn đoán lỗi bằng Kubernetes events, Pod logs, API health và dữ liệu của từng pipeline.
9. Xử lý retry, backlog, rate limit, permission và dependency saturation an toàn.
10. Viết incident report có bằng chứng và action ngăn lỗi tái diễn.

## 1. Bản đồ pipeline cần quan sát

### 1.1. Software Catalog

Catalog không chỉ đọc một file catalog-info.yaml. Entity có thể được đưa vào hệ thống qua static location, entity provider hoặc các integration như SCM. Sau đó Catalog processing engine đọc location, phân tích descriptor, chạy processors, xác thực entity và cập nhật các quan hệ/metadata đã được xử lý. Catalog lưu entity state để frontend và các plugin khác truy vấn.

```mermaid
flowchart LR
    A[Git / URL / Static Location] --> B[Location hoặc Entity Provider]
    B --> C[Discovery / Read descriptor]
    C --> D[Parse + Validate]
    D --> E[Entity Processors]
    E --> F[Stitching / Relations]
    F --> G[Catalog Database]
    G --> H[Catalog API / Entity page]
    G --> I[Search Catalog Collator]
```

Các giai đoạn có lỗi khác nhau:

- **Discovery:** không tìm được location, provider không chạy, SCM API không trả dữ liệu hoặc URL không truy cập được.
- **Read/parse:** file không tồn tại, sai định dạng YAML, encoding hoặc descriptor không thể đọc.
- **Validation:** thiếu field bắt buộc, entity reference sai hoặc metadata không hợp lệ.
- **Processing:** processor lỗi khi chuẩn hóa entity, resolve relation hoặc gọi dependency.
- **Stitching:** entity được lưu nhưng relation/metadata tính toán không đúng hoặc chưa cập nhật.
- **Persistence/API:** entity đã xử lý nhưng database, API hoặc cache khiến dữ liệu không hiển thị như mong đợi.

### 1.2. Search indexing

Search thường lấy dữ liệu từ các collator, ví dụ catalog entities hoặc TechDocs, chuyển chúng thành document và cập nhật search engine/index. Việc Catalog có entity không đồng nghĩa Search index đã có document mới. Tương tự, TechDocs publish thành công không tự chứng minh collator đã thu thập tài liệu và index đã được cập nhật.

```mermaid
flowchart TD
    C[Catalog API] --> CC[Catalog Search Collator]
    T[TechDocs Storage / Metadata] --> TC[TechDocs Search Collator]
    CC --> N[Normalize documents]
    TC --> N
    N --> S[Search indexing task]
    S --> E[Search engine / index]
    E --> Q[Search API]
    Q --> U[Portal search UI]
```

Search có thể dùng engine và collator khác nhau tùy cấu hình. Hãy xác định các collator thực sự được bật, lịch chạy, index target và cơ chế update/delete document của triển khai.

### 1.3. TechDocs build và publish

TechDocs gồm bước đọc source documentation, build site và publish output vào storage. Frontend TechDocs reader sau đó đọc nội dung đã publish thông qua backend/storage integration. Search indexing của TechDocs là một luồng liên quan nhưng riêng biệt.

```mermaid
flowchart LR
    R[Repository: docs + mkdocs.yml] --> B[TechDocs Builder]
    B --> O[Static site output]
    O --> P[TechDocs Publisher]
    P --> S[Object storage / local storage]
    S --> API[TechDocs backend API]
    API --> UI[TechDocs Reader]
    S --> C[TechDocs Search Collator]
    C --> I[Search Index]
```

Một build có thể pass nhưng publish thất bại do credential, bucket permission hoặc storage endpoint. Publish có thể pass nhưng reader vẫn lỗi vì URL, proxy hoặc permission. Reader hoạt động nhưng kết quả tìm kiếm thiếu tài liệu có thể là lỗi collator/index freshness.

### 1.4. Health của backend không bằng health của pipeline

Backend process trả HTTP health thành công chỉ chứng minh process đang chạy và đáp ứng endpoint health đó. Nó không chứng minh:

- Catalog provider đã refresh thành công.
- Entity processing không có lỗi.
- Search index đã cập nhật.
- TechDocs builder/publisher đang hoạt động.
- Developer có thể tìm và mở tài liệu mới.

Thiết kế health theo nhiều tầng: process health, dependency health, pipeline progress và user-visible workflow.

## 2. Xác định SLI và SLO cho từng pipeline

### 2.1. Freshness là chỉ số vận hành quan trọng

Với portal developer, dữ liệu cũ thường nguy hiểm hơn lỗi hiển thị rõ. Một Component mới có thể không xuất hiện trong catalog; ownership đã đổi nhưng trang entity vẫn hiển thị owner cũ; TechDocs đã publish nhưng Search chưa tìm thấy trang mới.

Định nghĩa freshness là thời gian từ khi nguồn thay đổi tới khi thay đổi đó xuất hiện ở nơi người dùng cần dùng:

- Catalog freshness: từ source update tới entity state mới trong Catalog.
- Search freshness: từ catalog/document update tới kết quả có thể tìm được.
- TechDocs freshness: từ docs commit tới bản tài liệu mới đọc được.

Không dùng thời điểm task bắt đầu thay cho thời điểm dữ liệu thực sự sẵn sàng. Ghi timestamp của source change, processing, publish/index và user-visible verification.

### 2.2. SLI đề xuất

| Pipeline | SLI | Cách đo |
|---|---|---|
| Discovery | Tỷ lệ location/provider refresh thành công | Thành công trên tổng refresh đã chạy |
| Discovery | Discovery freshness | Tuổi của lần source scan/refresh thành công gần nhất |
| Processing | Entity processing success rate | Entity được xử lý thành công trên tổng entity được thử |
| Processing | Processing duration | Thời gian từ nhận source tới entity state được cập nhật |
| Processing | Entity error backlog | Số entity đang có lỗi hoặc chờ retry |
| Catalog | Entity freshness | Tuổi của entity so với source revision/update time |
| Search | Indexing success rate | Số batch/document được index thành công |
| Search | Search freshness | Độ trễ từ thay đổi source tới query trả nội dung mới |
| TechDocs | Build success rate | Build thành công trên tổng build |
| TechDocs | Publish success rate | Output publish thành công trên tổng build output |
| TechDocs | Docs availability | Tỷ lệ tài liệu được mở thành công qua reader |
| Cross-pipeline | User workflow success | Developer tìm Component và mở đúng TechDocs thành công |

### 2.3. Ví dụ SLO

Các con số sau chỉ là ví dụ để minh họa cách định nghĩa. Platform team cần chọn ngưỡng từ nhu cầu developer, volume, lịch refresh và năng lực dependency:

| SLI | Ví dụ mục tiêu |
|---|---|
| Catalog source freshness | 95% source change xuất hiện trong 10 phút |
| Catalog processing | 99% entity update không có processing error trong 30 phút |
| Search freshness | 95% thay đổi được tìm thấy trong 15 phút |
| TechDocs publish | 99% build được publish thành công trong cửa sổ đã định |
| TechDocs availability | 99.9% request đọc tài liệu thành công |
| Cross-pipeline workflow | 99% synthetic journey tìm entity và mở docs thành công |

SLO phải chỉ rõ cửa sổ đo, mẫu số, cách loại trừ planned maintenance, nguồn timestamp và cách xử lý dữ liệu stale. Không đặt SLO chỉ dựa trên thời gian cron nếu queue/backlog có thể làm dữ liệu trễ thêm.

### 2.4. Freshness và success rate cần được đọc cùng nhau

Một pipeline có success rate 100% nhưng lần chạy thành công cuối cách đây hai ngày vẫn không khỏe. Ngược lại, một batch có một số item lỗi nhưng phần lớn dữ liệu mới đã đến người dùng có thể cần cảnh báo theo phạm vi, không nhất thiết outage toàn hệ thống.

Dashboard nên hiển thị:

- Last successful run timestamp.
- Age của dữ liệu mới nhất.
- Thời gian từ source update tới user-visible update.
- Success/failure count và backlog.
- Số item bị lỗi lâu hơn ngưỡng.
- Sample count và telemetry freshness.

## 3. Thiết kế observability chung

### 3.1. Metrics, logs và traces bổ sung cho nhau

| Tín hiệu | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Metrics | Có vấn đề không, mức độ và xu hướng ra sao? | Error rate, duration, backlog, freshness |
| Logs | Item hoặc bước cụ thể nào lỗi và vì sao? | Entity ref, location, processor, task ID, error class |
| Traces | Request/task đi qua những thành phần nào và chậm ở đâu? | Provider call, DB query, object storage publish |
| Events | Có thay đổi vận hành nào xảy ra cùng lúc? | Deploy, secret rotation, provider config, restart |

Metrics dùng label có cardinality kiểm soát. Không đưa raw entity payload, user ID, repository URL chứa credential hoặc document body vào metric label.

### 3.2. Correlation fields

Chuẩn hóa các field sau trong log/trace nếu có thể:

- Timestamp UTC.
- Service/component và environment.
- Release ID, commit hoặc image digest.
- Pipeline name và stage.
- Catalog entity ref hoặc location ID đã chuẩn hóa.
- Provider/collator/processor name.
- Task/run ID.
- Correlation ID/trace ID.
- Error class và retry attempt.
- Source revision hoặc content version.

Không ghi access token, OAuth code, cookie, secret hoặc payload chứa PII. Dùng identifier cần thiết để truy vết nhưng phải tuân thủ retention và access policy.

### 3.3. Metric naming convention

Backstage không đảm bảo mọi triển khai có sẵn cùng bộ metric cho Catalog, Search và TechDocs. Có thể instrument thêm metric theo convention nội bộ. Ví dụ tên gợi ý:

| Metric ví dụ | Type | Ý nghĩa |
|---|---|---|
| backstage_catalog_refresh_total | Counter | Số lần refresh theo outcome |
| backstage_catalog_processing_total | Counter | Số entity processing theo outcome |
| backstage_catalog_processing_duration_seconds | Histogram | Thời gian xử lý entity |
| backstage_catalog_processing_backlog | Gauge | Số entity chờ xử lý/retry |
| backstage_catalog_oldest_pending_age_seconds | Gauge | Tuổi item pending lâu nhất |
| backstage_search_index_runs_total | Counter | Số lần indexing theo outcome |
| backstage_search_index_duration_seconds | Histogram | Thời gian một indexing run |
| backstage_search_documents_total | Gauge | Số document theo index/collator |
| backstage_techdocs_builds_total | Counter | Build outcome |
| backstage_techdocs_publish_total | Counter | Publish outcome |
| backstage_techdocs_build_duration_seconds | Histogram | Build duration |
| backstage_techdocs_publish_duration_seconds | Histogram | Publish duration |
| backstage_techdocs_oldest_unpublished_age_seconds | Gauge | Tuổi docs chưa publish |

Đây là metric contract đề xuất. Nếu dùng tên khác, giữ nguyên semantics và dashboard mapping. Không giả định các metric này tự xuất hiện chỉ vì đã cài Backstage; cần kiểm tra instrumentation hiện có hoặc bổ sung instrumentation qua plugin/telemetry layer.

### 3.4. Log có cấu trúc

Ví dụ một log Catalog processing:

```json
{
  "timestamp": "2026-11-30T08:15:21Z",
  "level": "error",
  "service": "backstage-backend",
  "pipeline": "catalog",
  "stage": "processing",
  "entityRef": "component:default/orders-api",
  "locationKey": "url:https://github.com/acme/orders-api/blob/main/catalog-info.yaml",
  "processor": "catalog-model",
  "errorClass": "EntityValidationError",
  "retryable": false,
  "releaseId": "portal-2026-11-30.2",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Ví dụ một log TechDocs publish:

```json
{
  "timestamp": "2026-11-30T08:17:04Z",
  "level": "error",
  "service": "backstage-backend",
  "pipeline": "techdocs",
  "stage": "publish",
  "entityRef": "component:default/orders-api",
  "sourceRevision": "8f21d6a",
  "publisher": "object-storage",
  "errorClass": "AccessDenied",
  "retryable": false,
  "releaseId": "portal-2026-11-30.2"
}
```

Các ví dụ là schema minh họa. Error message chi tiết nên được redact; log có entityRef và source revision để truy vết nhưng không chứa secret hay nội dung tài liệu.

### 3.5. Trace một workflow xuyên pipeline

Một developer sửa catalog-info.yaml và docs trong cùng repository. Có thể tạo trace/event correlation theo source revision:

1. SCM provider phát hiện commit.
2. Catalog refresh đọc descriptor.
3. Processing/stitching cập nhật entity.
4. Catalog search collator đưa entity vào index.
5. TechDocs builder build docs của revision.
6. Publisher ghi output.
7. TechDocs collator cập nhật search index.
8. Synthetic check tìm entity và mở docs.

Không phải mọi thành phần Backstage đều tự chia sẻ một distributed trace. Nếu trace không xuyên được, dùng release/source revision, entityRef và task ID làm correlation keys trong logs/metrics.

## 4. Giám sát Catalog discovery

### 4.1. Những điểm cần quan sát

Discovery bắt đầu từ nơi Backstage biết nguồn entity:

- Static catalog locations trong cấu hình.
- Location entity được đăng ký qua API/import.
- Entity providers từ SCM hoặc hệ thống khác.
- Repository/event provider phát hiện descriptor mới.
- URL và file path trỏ tới catalog descriptor.

Theo dõi:

- Số location/provider được cấu hình và đang hoạt động.
- Thời điểm refresh/scan thành công gần nhất.
- Refresh duration và error rate.
- SCM/API request status, rate limit và latency.
- Số descriptor được phát hiện.
- Số location bị mất hoặc bị đánh dấu không còn hợp lệ.
- Số entity dự kiến so với entity được phát hiện.

### 4.2. Phân biệt discovery với processing

Nếu repository mới không xuất hiện:

- Nếu provider không gọi SCM hoặc không phát hiện repo, điều tra discovery.
- Nếu location được tạo nhưng descriptor URL trả 404, điều tra source path/permission.
- Nếu descriptor được đọc nhưng entity bị từ chối, điều tra parse/validation.
- Nếu entity có trong Catalog nhưng quan hệ sai, điều tra processor/stitching.

Đừng sửa processor khi provider chưa hề phát hiện repository. Dùng source event và location key để tìm giai đoạn đầu tiên không có output.

### 4.3. Discovery health checks

Một synthetic check có thể:

1. Đọc một repository test đã được cấu hình.
2. Xác minh provider/location nhìn thấy descriptor.
3. Xác minh entity test có trong Catalog trong freshness budget.
4. Xác minh source revision tương ứng đã được xử lý.

Không tạo hàng loạt repository hoặc entity production cho synthetic test. Dùng fixture/tenant/namespace dành riêng cho monitoring và có cleanup policy.

## 5. Giám sát Catalog processing và stitching

### 5.1. Các lớp lỗi processing

| Lớp | Dấu hiệu | Ví dụ |
|---|---|---|
| Parse | Descriptor không đọc được | YAML syntax/encoding error |
| Validation | Entity không hợp lệ | Thiếu name, kind hoặc spec field |
| Processor | Lỗi khi xử lý entity | Relation/metadata processor throw exception |
| External lookup | Dependency không phản hồi | SCM API, identity provider hoặc HTTP lookup timeout |
| Stitching | Quan hệ/metadata không đúng | Owner/system relation thiếu hoặc stale |
| Persistence | Entity state không cập nhật | DB connection/transaction error |

Một lỗi validation thường không nên retry liên tục nếu descriptor chưa thay đổi. Một lỗi timeout tới SCM có thể retry theo backoff. Phân loại retryable/non-retryable để tránh backlog vô ích.

### 5.2. Theo dõi backlog và age

Backlog tăng có thể do:

- Provider phát hiện nhiều source hơn khả năng xử lý.
- Processor chậm hoặc gọi external API theo từng entity.
- Database connection pool thiếu.
- Rate limit của SCM.
- Retry loop tạo thêm công việc.
- Một nhóm entity lỗi liên tục chiếm thời gian worker.

Theo dõi cả backlog size và oldest pending age. Backlog nhỏ nhưng item cũ nhiều giờ vẫn có thể vi phạm freshness SLO.

### 5.3. Entity error budget

Không chỉ đo tỷ lệ thành công toàn catalog. Chia theo kind, provider, processor và namespace. Một provider quan trọng bị lỗi toàn bộ có thể bị che bởi hàng nghìn entity khác vẫn cập nhật thành công.

Các câu hỏi cần trả lời:

- Entity nào lỗi và từ source nào?
- Lỗi xuất hiện sau commit/deploy nào?
- Lỗi có lặp lại ở cùng processor không?
- Có bao nhiêu entity bị ảnh hưởng?
- Có entity critical như System/Group/Component owner bị stale không?
- Retry có làm tình hình tốt hơn hay chỉ tăng load?

### 5.4. Kiểm tra entity qua Catalog API

Có thể dùng API đọc của Catalog để xác minh entity cụ thể. Ví dụ:

```bash
curl -sS \
  'https://portal.example.com/api/catalog/entities/by-name/component/default/orders-api' \
  -H 'Accept: application/json'
```

Endpoint, auth và query syntax có thể khác theo Backstage version/proxy. Dùng endpoint read-only được tổ chức cho phép và xác minh entityRef chính xác. Không đưa token vào command history; dùng cơ chế auth an toàn của môi trường.

Khi điều tra, so sánh metadata trong response với catalog-info.yaml source. Nếu source mới nhưng entity state cũ, tìm thời điểm refresh/processing. Nếu entity response mới nhưng UI cũ, kiểm tra cache/frontend/API route.

## 6. Giám sát Search indexing

### 6.1. Những giai đoạn cần quan sát

Search có ít nhất các bước logic:

1. Collator được đăng ký và scheduler gọi đúng lịch.
2. Collator lấy source documents từ Catalog, TechDocs hoặc nguồn khác.
3. Document được normalize và gắn metadata.
4. Indexing task ghi hoặc cập nhật document vào search engine/index.
5. Delete/update được áp dụng cho document không còn tồn tại.
6. Search API trả document và frontend hiển thị kết quả.

Một collator có thể chạy thành công nhưng search engine từ chối bulk write. Index có thể cập nhật nhưng frontend query sai filter hoặc quyền. Theo dõi từng bước.

### 6.2. Chỉ số Search

- Last successful collator run.
- Collator run duration và outcome.
- Số document được đọc, tạo, cập nhật và xóa.
- Bulk indexing failure/retry count.
- Index document count theo collator.
- Search engine write latency và health.
- Search query latency/error rate.
- Freshness của document test.
- Tỷ lệ synthetic query tìm thấy kết quả mong đợi.

Không coi document count không đổi là lỗi nếu source không có thay đổi. Kết hợp document count với source revision, run outcome và synthetic query.

### 6.3. Kiểm tra index freshness

Tạo một Component test có tên và mô tả riêng cho monitoring. Khi source update:

1. Xác minh Catalog entity đã cập nhật.
2. Chờ collator chạy theo lịch hoặc trigger theo cơ chế được hỗ trợ.
3. Query Search API bằng term duy nhất của test entity.
4. Kiểm tra kết quả chứa entityRef và metadata mới.
5. Ghi source update time, catalog update time và search visible time.

Nếu entity mới có trong Catalog nhưng chưa có trong Search, discovery/processing đã đi qua nhưng Search collator/index chưa hoàn tất.

### 6.4. Reindex có kiểm soát

Khi nghi ngờ index hỏng:

- Kiểm tra search engine health, index mapping và bulk errors.
- Xác định collator nào gây lỗi.
- Kiểm tra credential, network và index permission.
- Xác minh cơ chế full rebuild/reindex được hỗ trợ ở version đang chạy.
- Ước lượng load và thời gian reindex trước khi thực hiện.
- Chọn maintenance window nếu reindex ảnh hưởng query hoặc tài nguyên.

Không xóa index production hoặc chạy full reindex liên tục chỉ để thử. Lưu index config, document count và error sample trước thao tác. Nếu dùng engine có alias/swap index, tuân theo quy trình blue-green index riêng của nền tảng.

## 7. Giám sát TechDocs build và publish

### 7.1. Tách build, publish và read

| Giai đoạn | Kiểm tra | Lỗi điển hình |
|---|---|---|
| Source discovery | Repository, docs path, mkdocs.yml | Repo/path không tồn tại, quyền SCM |
| Build | MkDocs, plugin, dependency | Syntax error, plugin missing, broken link |
| Artifact | Static site output | Thiếu index page, output rỗng |
| Publish | Publisher/storage | IAM denied, bucket/network, path conflict |
| Read | TechDocs backend/reader | URL, permission, proxy hoặc storage read fail |
| Search | TechDocs collator/index | Collator stale, document không được index |

Dashboard chỉ có một metric “TechDocs successful” là chưa đủ nếu không biết thành công ở bước nào.

### 7.2. Metrics TechDocs

- Build count/success/failure theo repository/entity.
- Build duration p50/p95/p99.
- Queue depth và oldest queued build age.
- Publisher success/failure và duration.
- Output artifact size.
- Storage write/read latency và error rate.
- Docs availability synthetic check.
- Search indexing freshness của docs.

Nếu dùng external builder, theo dõi cả queue/service bên ngoài và callback/status trả về Backstage. Nếu dùng local builder, theo dõi CPU/memory của backend worker để build không làm ảnh hưởng API request.

### 7.3. Kiểm tra TechDocs annotation và source

Một Component thường cần annotation TechDocs trỏ tới source, ví dụ:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir:.
```

Giá trị annotation phải khớp vị trí tài liệu thực tế. Nếu source docs nằm trong subdirectory, dùng reference phù hợp với layout và TechDocs configuration. Xác minh:

- Component entity có annotation.
- Repository chứa mkdocs.yml và docs path đúng.
- Builder nhìn thấy source revision mới.
- Publisher ghi output vào path tương ứng entity.
- Reader có thể truy cập output.

### 7.4. Build pass nhưng publish fail

Dấu hiệu:

- Build log kết thúc thành công.
- Static output được tạo.
- Publish step báo permission denied, bucket not found hoặc network timeout.
- TechDocs reader vẫn hiển thị bản cũ hoặc 404.

Kiểm tra credential/role của publisher, bucket/container, prefix/path, endpoint, encryption policy và network egress. Không cấp quyền bucket rộng hơn chỉ để làm task pass; cấp quyền tối thiểu cho path mà TechDocs publisher cần.

### 7.5. Publish pass nhưng reader fail

Nếu publisher báo thành công:

1. Xác minh object/output tồn tại bằng quyền read-only.
2. Kiểm tra URL/path được tạo cho entity.
3. Kiểm tra TechDocs backend storage configuration.
4. Kiểm tra ingress/proxy và browser network.
5. Kiểm tra quyền truy cập tài liệu và entity identity.
6. Kiểm tra cache/CDN nếu có.

Không nhầm storage write success với user-visible availability.

## 8. Dashboard theo pipeline

### 8.1. Dashboard tổng quan

Dashboard cấp portal nên có:

- Backend availability và API latency.
- Catalog discovery refresh age.
- Catalog processing success/error/backlog.
- Search collator last run, index errors và freshness.
- TechDocs build/publish success và oldest pending age.
- Database health, connection pool và query latency.
- SCM/provider API latency, error và rate limit.
- Release/deploy markers.
- Synthetic user journey status.

### 8.2. Dashboard Catalog

Panel đề xuất:

1. Provider/location refresh rate và last success.
2. Discovered descriptor count.
3. Entity processing success/failure theo processor.
4. Processing duration histogram.
5. Oldest pending/error entity age.
6. Entity count theo kind/namespace.
7. Entity relation/owner missing count.
8. Source revision so với catalog update revision.

### 8.3. Dashboard Search

Panel đề xuất:

1. Collator run outcome và duration.
2. Documents fetched/upserted/deleted.
3. Bulk indexing errors và retry.
4. Index document count theo collator.
5. Search engine health/write latency.
6. Query p95/p99 và error rate.
7. Synthetic query freshness.

### 8.4. Dashboard TechDocs

Panel đề xuất:

1. Build queue depth/age.
2. Build success/failure theo repo/entity.
3. Build duration và artifact size.
4. Publish success/failure theo publisher.
5. Storage write/read latency.
6. Reader availability synthetic check.
7. TechDocs search freshness.

### 8.5. Dashboard cross-pipeline

Một dashboard tổng hợp cần thể hiện chuỗi:

Source changed → Catalog discovered → Entity processed → Search indexed → TechDocs built → TechDocs published → User can find and read.

Gắn deploy marker khi Backstage backend, frontend, plugin, config, provider hoặc builder thay đổi. Khi freshness giảm sau deploy, reviewer có thể đối chiếu trực tiếp với release marker.

## 9. Alerting có ngữ cảnh

### 9.1. Alert theo symptom và impact

| Alert | Điều kiện ví dụ | Severity gợi ý |
|---|---|---|
| Catalog provider stale | Không có refresh success trong freshness budget | Warning/Critical theo provider |
| Entity processing errors spike | Error rate vượt baseline và kéo dài | Warning |
| Critical entity stale | Group/System/Component owner quan trọng không cập nhật | Critical |
| Search indexing stale | Search test document không xuất hiện trong budget | Warning/Critical |
| Search engine unavailable | Health check hoặc write/query failure | Critical |
| TechDocs build failure spike | Build failures vượt threshold | Warning |
| TechDocs publish backlog | Oldest unpublished age vượt SLO | Warning/Critical |
| Docs reader unavailable | Synthetic read liên tục fail | Critical |
| Cross-pipeline journey failed | Developer không thể tìm entity và mở docs | Critical |

### 9.2. Tránh alert noise

- Dùng for duration phù hợp với lịch refresh và retry.
- Alert theo oldest age và freshness, không chỉ theo một error log.
- Phân biệt lỗi transient có retry với lỗi permanent như validation.
- Gộp alert theo provider/collator để không tạo hàng trăm incident giống nhau.
- Thêm runbook link và owner cho từng alert.
- Dùng inhibition để một dependency outage không tạo quá nhiều alert thứ cấp.

### 9.3. Ví dụ PromQL minh họa

Metric dưới đây là metric contract giả định do nhóm đã instrument. Điều chỉnh tên metric/label theo hệ thống thật.

```promql
sum(rate(backstage_catalog_processing_total{outcome="error"}[5m]))
/
clamp_min(sum(rate(backstage_catalog_processing_total[5m])), 1)
```

Tỷ lệ entity processing error trong cửa sổ 5 phút.

```promql
max(backstage_catalog_oldest_pending_age_seconds)
```

Tuổi item pending lâu nhất. Alert khi vượt freshness budget đã đặt.

```promql
sum(rate(backstage_techdocs_publish_total{outcome="error"}[15m]))
/
clamp_min(sum(rate(backstage_techdocs_publish_total[15m])), 1)
```

Tỷ lệ publish failure. Không alert chỉ dựa trên tỷ lệ nếu số lần publish quá nhỏ; thêm minimum sample hoặc điều kiện oldest unpublished age.

## 10. Chẩn đoán theo thứ tự và bằng chứng

### 10.1. Xác định điều người dùng không làm được

Bắt đầu bằng workflow:

- Repository mới không xuất hiện trong Catalog?
- Entity có trong Catalog nhưng owner/relation sai?
- Entity đúng nhưng không tìm thấy qua Search?
- TechDocs không build, không publish hay không đọc được?
- Search trả kết quả cũ dù Catalog đã cập nhật?

Ghi entityRef, repository/source revision, thời điểm thay đổi, user-visible URL và release ID. Tránh bắt đầu bằng việc restart toàn bộ backend vì có thể xóa dấu hiệu lỗi và không giải quyết nguyên nhân.

### 10.2. Tìm stage đầu tiên không có output

Đối với một thay đổi source, lập timeline:

| Stage | Bằng chứng cần có | Nếu thiếu |
|---|---|---|
| Source changed | Commit/revision/timestamp | Kiểm tra SCM source |
| Discovery | Provider/location scan thấy source | Provider, schedule, SCM auth |
| Descriptor read | File fetch thành công | URL/path/permission/network |
| Processing | Entity parse/validate/process | YAML, schema, processor logs |
| Catalog persistence | Entity API trả state mới | DB, transaction, refresh state |
| Search collator | Document được thu thập | Collator schedule/source query |
| Search index | Document upsert thành công | Engine, mapping, bulk errors |
| TechDocs build | Artifact site tạo thành công | MkDocs, plugin, dependency |
| TechDocs publish | Artifact ghi vào storage | Publisher/IAM/network/path |
| User-visible | Query và reader trả nội dung mới | API/proxy/cache/permission |

Stage đầu tiên không có bằng chứng thường là nơi bắt đầu điều tra sâu. Tuy nhiên, vẫn kiểm tra dependency dùng chung và lỗi upstream có thể ảnh hưởng nhiều stage.

### 10.3. Phân biệt stale data với missing data

- **Missing:** entity/document chưa từng được tạo hoặc đã bị xóa.
- **Stale:** entity/document tồn tại nhưng không phản ánh source revision mới.
- **Partial:** một số field/relation/document cập nhật, phần còn lại chưa.
- **Unavailable:** dữ liệu tồn tại nhưng API/storage/search engine không phục vụ được.

Mỗi trạng thái có hướng xử lý khác nhau. Recreate entity hoặc reindex toàn bộ không phải lựa chọn đầu tiên nếu chỉ một provider/processor đang lỗi.

## 11. Kubernetes và container diagnostics

### 11.1. Kiểm tra Pod và rollout

```bash
kubectl -n backstage get pods -l app=backstage -o wide
kubectl -n backstage get deployment backstage
kubectl -n backstage rollout status deployment/backstage
kubectl -n backstage get events --sort-by=.lastTimestamp
```

Kiểm tra restart count, readiness, OOMKilled, image digest, Pod age, node placement và rollout marker. Một replica lỗi có thể tạo kết quả chập chờn nếu request được phân phối qua nhiều Pod.

### 11.2. Đọc logs có giới hạn

```bash
kubectl -n backstage logs deployment/backstage --since=30m
kubectl -n backstage logs <pod-name> -c backend --since=30m
kubectl -n backstage logs <pod-name> -c backend --previous
```

Tên container phải khớp deployment. --previous chỉ có log nếu container đã restart và runtime còn lưu log cũ. Dùng log aggregation để lọc theo pipeline, entityRef và task ID; không tải toàn bộ log không giới hạn vào terminal.

### 11.3. Kiểm tra resource và dependency

```bash
kubectl -n backstage top pods -l app=backstage
kubectl -n backstage describe pod <pod-name>
kubectl -n backstage get service,endpointslice
```

kubectl top cần Metrics Server. Kiểm tra CPU throttling, memory pressure, DB connection pool, DNS, egress, object storage và SCM API. Nếu TechDocs build chạy trong cùng backend process, CPU/memory pressure có thể làm API latency tăng; cân nhắc external builder hoặc worker separation theo kiến trúc.

### 11.4. Kiểm tra config và secret reference

Đối chiếu config mount, environment variable name, secret version và service account permission. Không in secret value. Nếu thay đổi Secret được inject qua environment variable, Pod cần được tạo lại để process nhận giá trị mới.

## 12. Các tình huống thường gặp

### 12.1. Repository mới không xuất hiện trong Catalog

**Khả năng:** provider schedule dừng, GitHub token thiếu quyền, rate limit, location URL sai hoặc descriptor path không tồn tại.

**Kiểm tra:** provider last success, SCM API status, location key, source revision và log discovery. Nếu provider chưa phát hiện repository, chưa cần điều tra processor.

### 12.2. Entity có trong Catalog nhưng owner/relation sai

**Khả năng:** owner entity không tồn tại, entityRef sai namespace/kind, processor/stitching chưa cập nhật hoặc source descriptor chưa refresh.

**Kiểm tra:** raw descriptor, entity API response, owner/group entity, relation và processing errors. Không gán owner mặc định để làm mất lỗi metadata.

### 12.3. Catalog đúng nhưng Search thiếu Component

**Khả năng:** collator chưa chạy, filter loại entity, indexing bulk error, search engine unavailable hoặc permission/query filter.

**Kiểm tra:** last collator run, document count, collator filter, bulk error, index health và synthetic query.

### 12.4. Search trả mô tả cũ

**Khả năng:** Catalog state đã mới nhưng index document chưa được upsert, collator cache hoặc index target sai.

**Kiểm tra:** so source revision, Catalog entity update, collator run ID và document version. Chỉ reindex phạm vi cần thiết sau khi tìm ra nguyên nhân.

### 12.5. TechDocs build lỗi

**Khả năng:** mkdocs.yml sai, plugin thiếu, docs path sai, dependency bị pin không tương thích hoặc builder image lỗi.

**Kiểm tra:** source revision, build log, MkDocs config, plugin version, dependency install và artifact output. Tái hiện build trên đúng builder image.

### 12.6. TechDocs build pass nhưng publish fail

**Khả năng:** publisher credential, IAM/bucket permission, storage endpoint, network hoặc object path.

**Kiểm tra:** publisher outcome, storage error, identity/role, bucket prefix và network egress. Không cấp quyền admin bucket cho backend.

### 12.7. TechDocs publish pass nhưng trang đọc 404

**Khả năng:** entity annotation/path sai, reader backend không truy cập storage, proxy rewrite hoặc entity ref khác namespace.

**Kiểm tra:** annotation, publish path, storage object, TechDocs API request và browser network.

### 12.8. TechDocs đọc được nhưng Search không tìm thấy

**Khả năng:** TechDocs collator chưa index, collator filter, document mapping hoặc index stale.

**Kiểm tra:** build/publish timestamps, collator last run, docs document count, index errors và synthetic query.

### 12.9. Lỗi tăng sau deploy

**Khả năng:** plugin/config/schema thay đổi, credential bị mất, runtime incompatibility, migration hoặc endpoint đổi.

**Kiểm tra:** release marker, config revision, package versions, startup logs, provider health và stage đầu tiên lỗi. Pause rollout nếu nhiều workflow bị ảnh hưởng; rollback chỉ khi schema/data còn tương thích.

## 13. Recovery và vận hành backlog

### 13.1. Pause trước khi retry hàng loạt

Khi provider hoặc collator tạo lỗi lớn:

1. Xác định nguồn và stage đang lỗi.
2. Tạm dừng mở rộng ingest/reindex/build nếu chúng gây thêm tải.
3. Giữ lại error sample và source revision.
4. Kiểm tra dependency rate limit, DB pool và storage quota.
5. Sửa nguyên nhân trước khi tăng concurrency/retry.
6. Chạy thử với một entity/repository/document nhỏ.
7. Theo dõi backlog drain và user-visible freshness.

### 13.2. Retry và dead-letter/quarantine

Retry phù hợp với lỗi transient như network timeout hoặc 429 sau backoff. Lỗi permanent như YAML invalid, missing owner hoặc mkdocs syntax error cần sửa source trước khi retry. Nếu hệ thống có quarantine/dead-letter mechanism, giữ item lỗi cùng context và cung cấp cách reprocess có kiểm soát.

Không tạo retry loop vô hạn. Dùng exponential backoff, jitter, maximum attempts và giới hạn concurrency. Tách retryable/non-retryable error để một descriptor sai không chiếm worker liên tục.

### 13.3. Reprocess một entity/document

Khi sửa một source:

- Xác minh source revision mới đã có.
- Trigger refresh theo API/UI được phép hoặc chờ schedule.
- Theo dõi entity processing đến khi state mới xuất hiện.
- Chạy Search collator/index update cho document liên quan theo cơ chế hỗ trợ.
- Build/publish lại TechDocs nếu docs thay đổi.
- Chạy synthetic user journey.

Không dùng full catalog refresh/full search reindex cho mọi lỗi đơn lẻ nếu hệ thống hỗ trợ xử lý phạm vi nhỏ hơn.

### 13.4. Khi nào rollback?

Rollback có thể phù hợp nếu deploy mới gây lỗi processing/indexing/publishing và bản cũ còn tương thích với database/schema/storage. Nếu migration hoặc output format đã thay đổi, rollback có thể không đủ; cần roll-forward hoặc repair. Trước khi rollback, lưu release/config revision, pipeline error sample và data state.

## 14. Synthetic monitoring cho developer journey

### 14.1. Catalog journey

Một synthetic journey có thể dùng Component test đã được phê duyệt:

1. Truy vấn entityRef cố định.
2. Xác minh entity tồn tại và owner đúng.
3. Xác minh relation tới System.
4. Ghi response time và source revision.

### 14.2. Search journey

1. Gửi query duy nhất cho Component test.
2. Xác minh kết quả có entityRef mong đợi.
3. Kiểm tra title/description version mới.
4. Ghi thời gian từ catalog update tới search visibility.

### 14.3. TechDocs journey

1. Mở TechDocs page của Component test.
2. Xác minh HTTP response và nội dung expected marker.
3. Kiểm tra asset/link quan trọng.
4. Ghi source revision/published version nếu có.

### 14.4. Cross-pipeline journey

Một journey tổng hợp có thể đo:

Source marker → Catalog entity marker → Search result marker → TechDocs page marker.

Nếu bất kỳ bước nào stale hoặc fail, ghi rõ stage. Synthetic test phải có timeout, rate limit, account riêng và không tạo side effect như publish repository production.

## 15. Runbook incident observability Backstage

| Bước | Hành động | Evidence cần lưu |
|---|---|---|
| 1. Detect | Xác định developer workflow nào fail/stale | URL, entityRef, timestamp, release ID |
| 2. Scope | Xác định Catalog, Search, TechDocs hay nhiều pipeline | Dashboard và synthetic result |
| 3. Timeline | So source change, provider, processing, indexing, build/publish | UTC timestamps và source revision |
| 4. Locate stage | Tìm stage đầu tiên thiếu output hoặc báo error | Logs, metrics, trace, task/provider ID |
| 5. Check dependency | SCM, DB, search engine, builder, object storage | Health, latency, rate limit, IAM |
| 6. Contain | Pause retry/reindex/build gây tải, giữ dữ liệu lỗi | Controller/task state |
| 7. Recover | Sửa source/config/permission hoặc reprocess phạm vi nhỏ | Change record và test result |
| 8. Verify | Chạy Catalog/Search/TechDocs synthetic journey | Freshness, response và content marker |
| 9. Close | Ghi root cause, impact và action owner | Incident report |

### 15.1. Điều kiện đóng incident

- Source change đã được phát hiện.
- Entity processing không còn lỗi critical và freshness đạt SLO.
- Search index trả dữ liệu mới cho query kiểm chứng.
- TechDocs build/publish/read pass nếu tài liệu bị ảnh hưởng.
- Backlog và oldest pending age trở lại ngưỡng.
- Dependency saturation/rate limit được giải quyết.
- Không còn retry loop hoặc item lỗi bị bỏ quên.
- Synthetic journey pass qua observation window.

### 15.2. Root cause report

Phân loại:

- **Confirmed:** có log, metric, trace, source revision hoặc config diff chứng minh.
- **Contributing factor:** làm lỗi tăng nặng nhưng không phải nguyên nhân đầu tiên.
- **Hypothesis:** cần thêm telemetry hoặc reproduction.
- **Unknown:** thiếu bằng chứng để kết luận.

Ví dụ: “Catalog provider phát hiện commit mới và entity được processing thành công. Catalog Search collator không chạy sau khi scheduler bị cấu hình sai, nên entity API mới nhưng index giữ document cũ. Đã sửa lịch collator, reindex phạm vi bị ảnh hưởng và xác minh synthetic query trả metadata mới.” Chỉ dùng kết luận này khi run log và query evidence xác nhận.

## 16. Checklist thiết kế observability

### Catalog

- [ ] Provider/location có last-success timestamp.
- [ ] Discovery count và source API errors được theo dõi.
- [ ] Parse/validation/processor errors được phân loại.
- [ ] Backlog size và oldest pending age có dashboard.
- [ ] Entity freshness và critical ownership relation được kiểm tra.
- [ ] Có synthetic Catalog entity test.

### Search

- [ ] Mỗi collator có run status và duration.
- [ ] Document fetched/upserted/deleted và bulk errors được đo.
- [ ] Search engine health và query latency được theo dõi.
- [ ] Có synthetic query kiểm tra index freshness.
- [ ] Reindex có runbook, capacity estimate và approval nếu cần.

### TechDocs

- [ ] Build queue, success/failure và duration được đo.
- [ ] Publish outcome, storage latency và permission errors được theo dõi.
- [ ] Reader availability được kiểm tra từ góc nhìn user.
- [ ] TechDocs search freshness được theo dõi riêng.
- [ ] Có source revision/published version để đối chiếu.

### Cross-pipeline

- [ ] Logs có timestamp UTC, entityRef, stage, release ID và correlation.
- [ ] Metrics không dùng label cardinality cao hoặc dữ liệu nhạy cảm.
- [ ] Dashboard có deploy marker và dependency health.
- [ ] Alert gắn owner, severity và runbook.
- [ ] SLO định nghĩa sample, window, freshness và user impact.
- [ ] Có synthetic journey từ source tới user-visible result.

## 17. Bài tập thực hành

### Bài tập 1 — Repository không xuất hiện

Một repository mới có catalog-info.yaml hợp lệ nhưng Component không xuất hiện sau 30 phút. Hãy xác định evidence cần thu thập trước khi kết luận processor lỗi.

**Gợi ý:** kiểm tra SCM provider schedule/last success, token scope, repository discovery, location creation, descriptor URL/path và fetch status. Nếu provider chưa phát hiện repo, lỗi nằm ở discovery hoặc integration.

### Bài tập 2 — Catalog đúng, Search stale

Entity API trả mô tả mới nhưng Search UI vẫn hiển thị mô tả cũ. Hãy xác định các bước cần kiểm tra.

**Gợi ý:** xem collator last run, document fetched/upserted, bulk indexing error, index target và query filter. Đo thời điểm catalog update so với search visibility.

### Bài tập 3 — TechDocs build pass nhưng người dùng gặp 404

CI báo build thành công, publisher báo success nhưng TechDocs reader trả 404. Hãy liệt kê ít nhất bốn lớp có thể sai.

**Gợi ý:** entity annotation/path, publisher prefix, storage object path, TechDocs backend config, permission, ingress/proxy route và entityRef namespace.

### Bài tập 4 — Backlog tăng do rate limit

Catalog provider gặp HTTP 429 từ SCM; hệ thống retry liên tục và backlog tăng. Hãy đề xuất cách phục hồi.

**Gợi ý:** giảm concurrency, exponential backoff + jitter, tôn trọng retry-after, phân loại error, tránh full refresh, theo dõi oldest age và chạy thử provider nhỏ sau khi rate limit giảm.

### Bài tập 5 — Đặt SLO cross-pipeline

Platform team muốn đảm bảo developer tìm được Component mới và đọc TechDocs trong 20 phút kể từ khi merge. Hãy xác định các timestamp, SLI và synthetic checks cần có.

**Gợi ý:** source commit time, discovery time, entity update time, search visible time, docs build/publish/read time. Định nghĩa end-to-end freshness, minimum sample và journey check cho catalog, search và TechDocs.

## Ghi nhớ

- Backstage homepage/API health không chứng minh Catalog, Search và TechDocs pipeline khỏe.
- Catalog discovery, entity processing/stitching, Search indexing và TechDocs build/publish/read là các giai đoạn riêng.
- Tìm stage đầu tiên thiếu output bằng timestamp, source revision, entityRef và task/provider ID.
- Theo dõi freshness, oldest backlog age và user-visible success cùng với error rate.
- Search collator/index có thể stale dù Catalog đã cập nhật.
- TechDocs build success không đồng nghĩa publish success hoặc reader availability.
- Metric names trong ví dụ là metric contract cần instrument, không phải metric mặc định được mọi Backstage release cung cấp.
- Retry transient có backoff; lỗi permanent cần sửa source trước khi reprocess.
- Reindex/rebuild toàn bộ chỉ thực hiện khi cần và đã tính capacity, không dùng như thao tác thử.
- Kết luận incident cần bằng chứng theo từng pipeline và synthetic journey từ source tới developer.
