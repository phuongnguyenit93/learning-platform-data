# Lập báo cáo sự cố kèm phiên bản, cấu hình đã che bí mật và trace ID

Một báo cáo sự cố tracing cần giúp người tiếp nhận tái dựng được điều gì đã xảy ra mà không phải truy cập tùy tiện vào hệ thống production hoặc dữ liệu nhạy cảm. Với Jaeger v2, bằng chứng thường nằm rải rác ở ứng dụng instrument, OpenTelemetry SDK, Collector pipeline, Kafka/Ingester nếu có, storage backend, Jaeger Query và Kubernetes. Nếu báo cáo chỉ ghi “không thấy trace” mà thiếu phiên bản, cấu hình hiệu lực, mốc thời gian và trace ID, đội vận hành khó phân biệt lỗi propagation, sampling, exporter, storage hay truy vấn.

Báo cáo tốt phải đủ chi tiết để tái hiện và đối chiếu nhưng không làm lộ password, token, private key, dữ liệu cá nhân hoặc payload trace không cần thiết. Cần lưu phiên bản chính xác của từng thành phần, nguồn cấu hình và revision đã triển khai; đính kèm cấu hình đã che bí mật nhưng vẫn giữ cấu trúc; cung cấp trace ID, span ID và khoảng thời gian có kiểm soát; đồng thời ghi rõ dữ kiện đã xác minh, giả thuyết và kết quả khắc phục.

## 1. Mục đích và phạm vi báo cáo

Báo cáo sự cố tracing có ba mục đích:

- **Điều phối xử lý:** mô tả mức độ ảnh hưởng, thành phần lỗi, owner và hành động đang thực hiện.
- **Tái dựng kỹ thuật:** cho phép đội khác hiểu phiên bản, cấu hình, luồng dữ liệu, trace mẫu và timeline mà không phải đoán.
- **Lưu bằng chứng:** hỗ trợ post-incident review, phân tích xu hướng, audit và cải tiến runbook.

Phạm vi nên bao gồm đường đi từ ứng dụng tới Jaeger Query:

```mermaid
flowchart LR
    A["Application / SDK"] --> B["OTLP receiver"]
    B --> C["Collector processors"]
    C --> D["Exporter / queue"]
    D --> E["Kafka / Ingester nếu có"]
    E --> F["Storage backend"]
    F --> G["Jaeger Query / UI"]
```

Không phải triển khai nào cũng có Kafka hoặc Ingester. Báo cáo phải đánh dấu rõ thành phần nào thực sự có trong kiến trúc, thành phần nào không áp dụng và endpoint nào nằm trên đường dữ liệu thực tế.

## 2. Thông tin nhận diện và mức độ sự cố

Phần đầu báo cáo cần định danh incident và phạm vi. Không đặt tiêu đề mơ hồ như “Jaeger lỗi”; hãy mô tả triệu chứng và phạm vi đã xác nhận, ví dụ “Trace từ checkout tới inventory thiếu span server sau rollout revision 42”.

| Trường | Nội dung cần ghi |
|---|---|
| Incident ID | Mã ticket/incident duy nhất |
| Tiêu đề | Triệu chứng, thành phần và phạm vi ảnh hưởng |
| Severity | SEV theo quy ước của tổ chức |
| Trạng thái | Investigating, Mitigating, Monitoring hoặc Resolved |
| Người điều phối | Incident Commander hoặc người chịu trách nhiệm |
| Owner kỹ thuật | Application, observability, platform, storage, security |
| Thời điểm phát hiện | Timestamp ISO 8601 kèm UTC offset hoặc UTC |
| Thời điểm bắt đầu ước tính | Dựa trên metric/log, ghi rõ mức độ chắc chắn |
| Thời điểm giảm tác động/phục hồi | Ghi riêng mitigation và recovery |
| Môi trường | Dev, staging, production; cluster, region, namespace |
| Phạm vi | Service, tenant, API, tỷ lệ request hoặc khoảng dữ liệu bị ảnh hưởng |

Phân biệt thời điểm alert phát hiện với thời điểm sự cố bắt đầu. Nếu chưa xác định được thời điểm bắt đầu, ghi “chưa xác định” và nêu khoảng dữ liệu đang điều tra. Không tự chọn timestamp dựa trên trace mẫu duy nhất.

## 3. Mô tả tác động bằng số liệu

Báo cáo cần nêu người dùng hoặc đội ứng dụng quan sát thấy điều gì. Ví dụ: trace mới không xuất hiện, trace có nhưng thiếu span downstream, truy vấn p95 tăng, một tenant không tìm thấy dữ liệu hoặc Collector từ chối OTLP.

Định lượng tác động bằng các chỉ số sẵn có:
- Số service/namespace/tenant bị ảnh hưởng và tổng số service trong phạm vi.
- Tỷ lệ OTLP accepted, refused hoặc export failure.
- Số span/giây trước, trong và sau sự cố.
- Queue utilization, oldest item age, retry count và Kafka consumer lag nếu có.
- Bulk rejection, indexing latency, shard health và disk usage của storage.
- Query success rate, latency và thời gian từ OTLP ACK tới lúc trace có thể tìm kiếm.
- Khoảng thời gian trace bị thiếu hoặc đến chậm.

Không suy ra tỷ lệ mất trace từ số kết quả hiển thị trên UI nếu chưa kiểm tra sampling, time range, query limit và tenant filter. Ghi công thức hoặc nguồn dashboard cho mỗi con số quan trọng.

## 4. Ghi phiên bản chính xác của toàn bộ chuỗi

Phiên bản là một phần của bằng chứng. Chỉ ghi “Jaeger v2” hoặc “OpenTelemetry mới nhất” là chưa đủ để tái hiện hành vi. Cần ghi version, image tag và tốt nhất là image digest cho từng workload.

| Thành phần | Thông tin nên lưu |
|---|---|
| Jaeger v2 | Release/version, image repository, tag, digest, build/distribution |
| Collector components | OpenTelemetry Collector version hoặc distribution version; receiver, processor, exporter, extension liên quan |
| Application | Service name, release/build, image tag/digest, deployment revision |
| OpenTelemetry SDK/agent | Language, SDK version, auto-instrumentation agent version, exporter/protocol |
| Kafka và Ingester | Broker version, client version, consumer image/version, topic và consumer group |
| Storage | OpenSearch/Elasticsearch hoặc backend khác, version, plugin version, index template revision |
| Kubernetes | Cluster version, node OS/runtime, namespace, workload revision |
| Gateway/proxy/mesh | Ingress controller, service mesh, proxy image/version và policy revision |

Ghi tag và digest riêng. Tag có thể bị thay đổi hoặc trỏ tới image khác theo thời gian; digest xác định image content đã chạy. Nếu pod trong cùng Deployment chạy nhiều digest trong lúc rollout, ghi danh sách từng revision/pod liên quan.

Ví dụ bảng inventory rút gọn:

```text
Jaeger: jaegertracing/jaeger:<release-tag> @ sha256:<image-digest>
Collector distribution: <distribution-name> <version>
Application: checkout <release> @ sha256:<image-digest>
OpenTelemetry SDK: <language> <sdk-version>
Storage: <backend> <version>
Kubernetes: <cluster-version>
```

Đây là placeholder minh họa, không phải version thực tế. Thay bằng dữ liệu lấy từ image metadata, pod spec, build manifest hoặc hệ thống release. Không suy ra version chỉ từ tên Deployment.

## 5. Ghi cấu hình hiệu lực và nguồn cấu hình

Jaeger v2 dùng cấu hình dựa trên OpenTelemetry Collector. Cần lưu cấu hình thực tế đã được workload nạp, không chỉ file values ban đầu. Cấu hình hiệu lực có thể được tạo từ ConfigMap, Secret reference, environment expansion, Helm values, Kustomize overlay, command-line arguments và default của component.

Với mỗi cấu hình liên quan, ghi:
- Tên file hoặc ConfigMap/Secret resource và key name, không ghi giá trị bí mật.
- Git commit, release tag hoặc revision đã triển khai.
- Namespace, Deployment/StatefulSet và pod revision sử dụng cấu hình.
- Component liên quan: receiver, processor, exporter, extension, service pipeline.
- Endpoint, protocol, port, batch, queue, retry, sampling và storage backend name.
- Thời điểm thay đổi và người/automation thực hiện.
- Cấu hình nào được render tại deploy time và cấu hình nào được nạp từ runtime.

Không đính kèm một file cấu hình cũ rồi gọi đó là cấu hình hiệu lực nếu pod đã nhận ConfigMap khác. Nếu không thể xuất cấu hình đã nạp, ghi rõ nguồn thay thế và giới hạn của bằng chứng.

## 6. Che bí mật nhưng giữ cấu trúc cấu hình

Trước khi đưa cấu hình vào ticket hoặc incident report, phải rà soát và redact thông tin xác thực. Các trường cần che gồm:
- Password, API key, bearer token, OAuth client secret và authorization header.
- Private key, client certificate có thông tin nhạy cảm, kubeconfig credential.
- URL có user/password hoặc query parameter chứa token.
- Cookie, session ID, signing secret và encryption key.
- PII hoặc dữ liệu nghiệp vụ trong attributes, resource attributes, log và span events.

Giữ lại tên khóa, kiểu dữ liệu, cấu trúc YAML và mối quan hệ giữa component để người khác vẫn hiểu cấu hình. Thay giá trị bí mật bằng marker nhất quán như `<REDACTED>`; nếu giá trị có format ảnh hưởng parsing, ghi rõ kiểu dữ liệu đã che.

Ví dụ cấu hình trước khi chia sẻ:

```yaml
exporters:
  jaeger_storage:
    trace_storage: primary
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - https://search.internal.example:9200
          username: <REDACTED>
          password: <REDACTED>
```

Ví dụ này minh họa cách che username/password trong bản báo cáo. Không thay đổi cấu hình đang chạy để tạo bản redact; tạo bản sao chỉ dùng cho báo cáo và đánh dấu rõ là sanitized. Giữ bản gốc trong kho cấu hình có kiểm soát truy cập nếu quy trình điều tra cần.

### 6.1. Redact có thể kiểm tra được

Áp dụng quy tắc thống nhất:

| Dữ liệu | Cách xử lý trong báo cáo |
|---|---|
| Password/token | Thay toàn bộ bằng `<REDACTED>` |
| Private key | Không đính kèm nội dung; ghi tên Secret/key và fingerprint nếu được phép |
| Host nội bộ | Giữ hostname đã phân loại hoặc thay bằng alias ổn định nếu cần |
| Namespace/service | Giữ nếu không nhạy cảm; nếu cần che, dùng alias nhất quán xuyên báo cáo |
| User ID/email/IP cá nhân | Loại bỏ hoặc pseudonymize theo chính sách |
| Trace/span ID | Giữ trong incident system được bảo vệ; che một phần khi chia sẻ rộng |
| Query string | Xóa token và tham số chứa dữ liệu cá nhân |

Không redact quá mức làm mất khả năng chẩn đoán. Ví dụ, nếu xóa tên receiver, port, processor và exporter khỏi YAML, người đọc không thể xác định pipeline nào đang chạy. Giữ cấu trúc và tên cấu hình, chỉ che giá trị nhạy cảm.

## 7. Cung cấp trace ID và span ID đúng cách

Trace ID là định danh dùng để nối các span thuộc cùng một trace. Với W3C Trace Context, trace ID có 32 ký tự hex (16 byte) và span ID có 16 ký tự hex (8 byte). Header `traceparent` thường mang version, trace ID, parent span ID và flags. Không nhầm request ID nghiệp vụ, correlation ID hoặc Kafka message key với trace ID.

Báo cáo nên ghi:
- Trace ID của request mẫu và nguồn lấy ID.
- Span ID liên quan, đặc biệt span bị thiếu hoặc có status lỗi.
- Parent span ID nếu cần chứng minh quan hệ giữa service.
- Service name, operation/span name và environment.
- Timestamp bắt đầu/kết thúc theo UTC.
- Trace ID kỳ vọng và trace ID thực tế nếu propagation bị chia.
- Link Jaeger UI/API chỉ khi hệ thống ticket có quyền truy cập tương ứng.

Trace ID thường không phải secret xác thực, nhưng là định danh có thể mở ra dữ liệu nhạy cảm khi kết hợp với Query API. Không đăng trace ID cùng link truy cập nội bộ lên kênh công khai. Tuân thủ quyền truy cập và retention của hệ thống incident.

Ví dụ định dạng placeholder:

```text
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
span_id: 00f067aa0ba902b7
parent_span_id: 00f067aa0ba902b8
service.name: checkout
service.version: 2.8.1
deployment.environment.name: production
timestamp_utc: 2026-12-09T10:15:30.125Z
```

Các ID trên chỉ là ví dụ định dạng, không đại diện một incident thực. Khi gửi báo cáo thật, thay bằng trace mẫu đã xác minh và kiểm soát quyền đọc.

## 8. Trace ID nào nên chọn làm bằng chứng?

Chọn một hoặc vài trace có thể tái hiện triệu chứng. Một trace tốt để báo cáo nên có:
- Request nghiệp vụ xác định được bằng thời điểm và service, nhưng không chứa PII không cần thiết.
- Trace ID lấy từ instrumentation hoặc Jaeger Query, không tự tạo bằng cách đoán.
- Span liên quan lỗi và span lân cận đủ để hiểu luồng.
- Service/version/pod metadata cho phép xác định workload đã tạo span.
- Thời gian và query scope đủ hẹp để tìm lại.
- Mô tả rõ trace có đầy đủ, thiếu span, bị chia hay chỉ xuất hiện chậm.

Nếu trace không tồn tại, ghi “không có trace ID được cấp” và cung cấp request ID nghiệp vụ đã được redact, timestamp, service, endpoint và bằng chứng OTLP. Không bịa trace ID hoặc dùng trace ID của request khác làm đại diện.

Nếu có nhiều trace ID liên quan, ghi từng ID cùng vai trò: một trace thành công, một trace lỗi, một trace sau khi khắc phục. Không gộp nhiều request vào một mô tả khiến người đọc tưởng chúng thuộc cùng trace.

## 9. Ghi thời gian và điều kiện truy vấn

Thời gian là yếu tố quan trọng vì Jaeger Query thường tìm theo time range. Ghi timestamp ISO 8601 và UTC offset, tốt nhất chuẩn hóa về UTC trong báo cáo. Đồng thời ghi clock skew đã biết giữa node hoặc service nếu có.

Đối với mỗi trace mẫu, lưu:
- Request start/end time và timezone.
- Span start/end time theo trace data.
- Thời điểm ứng dụng export OTLP nếu có log.
- Thời điểm Collector nhận và exporter gửi.
- Thời điểm storage index/refresh hoặc Query lần đầu tìm thấy.
- Khoảng thời gian đã dùng khi tìm kiếm trong UI/API.

Không kết luận trace mất chỉ vì tìm ở một time range quá hẹp. Timestamp có thể khác do clock skew, timezone hiển thị hoặc request kéo dài qua ranh giới phút/giờ. Nếu Query chưa thấy ngay sau khi exporter báo thành công, ghi nhận indexing/refresh delay thay vì gộp thành lỗi ingestion.

## 10. Bằng chứng cấu hình Kubernetes

Với mỗi workload liên quan, ghi namespace, Deployment/StatefulSet name, revision, pod name, node, image tag/digest và thời điểm pod khởi tạo. Cấu hình có thể thay đổi giữa các pod trong rolling update, vì vậy một bản manifest chung chưa đủ nếu incident xảy ra trong rollout.

Thông tin nên lưu:
- `kubectl get deploy,statefulset,daemonset` output đã loại bỏ trường nhạy cảm nếu cần.
- Pod description và events liên quan readiness, restart, OOMKilled, scheduling hoặc volume.
- Service và EndpointSlice cho OTLP, Query và các dependency.
- ConfigMap/Secret metadata: tên, key names, resourceVersion hoặc checksum; không dump secret data.
- HPA/PDB và replica count tại thời điểm sự cố.
- NetworkPolicy, ingress/gateway revision hoặc service mesh policy liên quan.
- Node condition, resource pressure và PVC/PV state nếu có.

Không đính kèm `kubectl get secret -o yaml` hoặc kubeconfig nguyên bản. Nếu cần xác nhận Secret đã thay đổi, ghi metadata, resourceVersion, key name và thời điểm rollout; không đưa data base64 vào báo cáo vì base64 không phải mã hóa bí mật.

## 11. Log và metrics cần liên kết

Báo cáo không cần sao chép hàng nghìn dòng log. Hãy trích đoạn nhỏ quanh thời điểm lỗi, giữ timestamp, logger/component, severity, error code và request/trace correlation đã redact.

Các nhóm bằng chứng:

| Thành phần | Log/metric nên liên kết |
|---|---|
| Application/SDK | Export error, propagation diagnostics, service version, request correlation |
| OTLP receiver | Accepted/refused spans, authentication, protocol errors, receiver logs |
| Processor | Batch, memory limiter, filter/sampling decisions, dropped spans |
| Exporter | Queue utilization/age, retry, timeout, request failure |
| Kafka/Ingester | Producer errors, broker/partition health, consumer lag, rebalance, offsets |
| Storage | Cluster health, shard, disk, bulk item errors, indexing latency |
| Query/UI | Query status, latency, backend/index selection, time range |
| Kubernetes | Pod restart, OOM, events, rollout revision, Service endpoints |

Ghi dashboard URL hoặc log search query trong hệ thống nội bộ nếu người đọc có quyền. Nếu trích log vào báo cáo, giữ nguyên ngữ cảnh đủ để hiểu lỗi nhưng redact token, URL query secrets, PII và payload span không cần thiết.

## 12. Timeline có dữ kiện và quyết định

Tạo timeline theo thứ tự thời gian. Mỗi dòng cần có timestamp, quan sát, nguồn, người thực hiện và kết quả. Tách “đã quan sát” khỏi “giả thuyết” và “hành động”.

| Thời điểm UTC | Loại | Sự kiện | Nguồn/owner |
|---|---|---|---|
| 10:12:04Z | Observation | OTLP refused tăng trên collector-a | Collector dashboard |
| 10:14:20Z | Observation | checkout exporter báo deadline exceeded | Application logs |
| 10:18:00Z | Hypothesis | NetworkPolicy mới có thể chặn egress tới collector | Platform owner |
| 10:21:15Z | Action | Rollback policy revision đã xác định | Platform owner |
| 10:23:40Z | Verification | Synthetic trace xuất hiện trong Query | Observability on-call |

Các mốc trên chỉ minh họa cách trình bày. Báo cáo thực tế phải dùng timestamp và nguồn thật. Không biến giả thuyết thành nguyên nhân gốc trước khi có bằng chứng.

## 13. Phân biệt dữ kiện, giả thuyết và kết luận

Để báo cáo có thể kiểm chứng, dùng nhãn rõ ràng:
- **Observed:** dữ liệu trực tiếp từ metric, log, trace, event hoặc cấu hình đã đọc.
- **Hypothesis:** giải thích đang được kiểm tra.
- **Confirmed cause:** nguyên nhân có bằng chứng hỗ trợ và loại trừ các giả thuyết chính.
- **Mitigation:** hành động giảm tác động, chưa chắc đã xử lý nguyên nhân gốc.
- **Recovery evidence:** kết quả test chứng minh dịch vụ hoạt động trở lại.

Ví dụ: “Queue exporter đạt 100% capacity” là observation nếu metric xác nhận. “Backend disk đầy” là hypothesis cho tới khi storage metric/event chứng minh. “Tăng dung lượng volume làm queue drain và bulk rejection trở về bình thường” là mitigation/recovery evidence; muốn kết luận nguyên nhân gốc vẫn cần timeline và thay đổi liên quan.

Không dùng ngôn ngữ chắc chắn như “do rollout” nếu chỉ biết sự cố xảy ra cùng thời điểm rollout. Ghi correlation và bằng chứng cần thêm để xác nhận causation.

## 14. Bản cấu hình đã redact nên giữ những gì?

Một bản cấu hình tốt cần đủ thông tin để thấy pipeline và giá trị vận hành nhưng không chứa secret:
- Component type và tên receiver/processor/exporter/extension.
- Pipeline traces và thứ tự processor.
- Endpoint host/port đã phân loại hoặc alias ổn định.
- Batch size, timeout, queue size, consumer count và retry policy.
- Storage backend name, index prefix đã được phép chia sẻ và TLS mode.
- Environment, namespace và resource attributes.
- Secret reference name/key name, không phải secret value.
- Image version, config revision và checksum của bản gốc nếu được phép.

Nếu cần so sánh trước/sau, cung cấp hai bản redact cùng schema và chỉ rõ field thay đổi. Có thể ghi checksum của bản cấu hình gốc trong kho hạn chế quyền; checksum không thay thế việc bảo vệ file gốc nhưng giúp xác định artifact tương ứng.

Ví dụ mô tả thay đổi:

```text
Before: batch.timeout = 5s; exporter.queue_size = 500
After:  batch.timeout = 2s; exporter.queue_size = 1500
Secret: jaeger-storage-credentials/password = <REDACTED>
Config revision: git:<commit-id>; rollout revision: <deployment-revision>
```

Các khóa trong ví dụ chỉ minh họa ý nghĩa. Dùng tên field đúng schema component đang chạy; không giả định exporter nào cũng có `queue_size` hoặc cùng đơn vị.

## 15. Bảo vệ và chia sẻ báo cáo

Incident report có thể chứa thông tin hạ tầng nội bộ, trace ID có thể tra cứu dữ liệu, và cấu hình có thể tiết lộ topology. Xếp loại báo cáo theo chính sách tổ chức và lưu trong hệ thống có kiểm soát truy cập.

Trước khi chia sẻ:
1. Xác định người nhận có cần xem trace ID, host nội bộ hoặc config chi tiết không.
2. Redact credential và dữ liệu cá nhân bằng quy tắc thống nhất.
3. Kiểm tra code block, URL, log line, annotation và screenshot; secret có thể xuất hiện ngoài phần cấu hình chính.
4. Xóa token khỏi query string và authorization header.
5. Giới hạn link Jaeger UI và log search theo nhóm được phép.
6. Lưu bản gốc trong kho evidence có audit nếu cần phục vụ điều tra.
7. Ghi lại người chia sẻ, thời điểm và phạm vi truy cập khi dữ liệu nhạy cảm.

Không gửi báo cáo production có trace payload đầy đủ vào kênh công khai hoặc hệ thống ticket không được phê duyệt. Khi cần chia sẻ ra ngoài tổ chức, tạo bản tóm tắt đã khử định danh và xin kiểm tra privacy/security theo quy trình.

## 16. Mẫu báo cáo sự cố có thể tái sử dụng

Mẫu dưới đây dùng làm khung cho ticket hoặc incident document. Thay placeholder bằng dữ kiện thực; nếu trường không áp dụng, ghi N/A thay vì bỏ qua mà không giải thích.

```text
INCIDENT
ID: <incident-id>
Title: <symptom + component + scope>
Severity / Status: <SEV-x / investigating|mitigating|monitoring|resolved>
Incident Commander: <owner>
Technical owners: <application / observability / platform / storage / security>
Environment / Cluster / Namespace: <environment>
First detected (UTC): <timestamp>
Estimated start (UTC): <timestamp or unknown>
Mitigated / Recovered (UTC): <timestamps>

IMPACT
Affected services / tenants: <list>
User-visible symptom: <what failed or degraded>
Scope and duration: <requests, spans, services, time window>
RPO/RTO impact: <target vs observed>

VERSIONS
Jaeger v2 image/tag/digest: <value>
Collector distribution/components: <versions>
Application image/build: <value>
OpenTelemetry SDK/agent: <language + version>
Kafka/Ingester: <version or N/A>
Storage backend/plugin: <version>
Kubernetes/ingress/mesh: <versions>

CONFIGURATION (SANITIZED)
Config source and revision: <Git commit / ConfigMap / rollout revision>
Collector pipeline: <receivers, processors, exporters>
OTLP endpoint/protocol: <redacted or internal alias>
Batch/queue/retry/sampling: <effective values>
Storage backend/index prefix: <approved alias>
Secret references: <resource/key names only>
Redaction performed by / at: <owner + timestamp>

TRACE EVIDENCE
Trace ID: <32 hex chars or not available>
Span ID(s): <16 hex chars>
Parent span ID(s): <if relevant>
Service / operation: <values>
Request correlation ID: <redacted or access-controlled>
Trace timestamps (UTC): <start/end>
Expected vs actual spans: <difference>
Jaeger query scope/link: <restricted link or query details>

OBSERVATIONS AND TIMELINE
<timestamp UTC> | <observation/action> | <source> | <owner>

ROOT CAUSE / HYPOTHESES
Confirmed cause: <evidence-backed statement or pending>
Contributing factors: <list>
Open hypotheses: <list and next test>

MITIGATION / RECOVERY
Actions and change references: <details>
Rollback plan/result: <details>
Recovery verification: <new trace ID, expected spans, query result>
Data loss/duplicate/privacy assessment: <result>

FOLLOW-UP
<action> | <owner> | <priority> | <due date> | <success criteria>
```

Không điền credential thật vào mẫu. Nếu trace ID hoặc link có thể mở dữ liệu nhạy cảm, đặt chúng trong trường được bảo vệ hoặc liên kết tới evidence store có authorization.

## 17. Checklist trước khi gửi báo cáo

- Incident ID, severity, trạng thái và owner đã rõ.
- Mô tả triệu chứng, phạm vi, thời gian và tác động bằng số liệu.
- Phiên bản Jaeger v2, Collector distribution, SDK/agent, storage và Kubernetes có tag/digest hoặc version.
- Cấu hình phản ánh revision thực tế của pod trong thời điểm sự cố.
- Bản cấu hình đã redact giữ cấu trúc nhưng không còn password, token, private key hoặc PII không cần thiết.
- Secret chỉ được tham chiếu bằng resource/key name, không đính kèm dữ liệu Secret.
- Trace ID là ID thật đã xác minh; span ID và parent relationship có ý nghĩa rõ ràng.
- Nếu không có trace ID, đã ghi rõ và cung cấp request correlation đã redact cùng thời gian.
- Timestamp dùng UTC hoặc ghi rõ timezone.
- Log/metric/trace evidence có nguồn và link truy cập phù hợp.
- Timeline phân biệt observation, hypothesis, action và recovery.
- Đã nêu giới hạn của dữ liệu chưa thu thập được.
- Báo cáo được lưu trong hệ thống có quyền truy cập và retention phù hợp.
- Có người chịu trách nhiệm cho action item và tiêu chí hoàn thành.

Báo cáo sự cố Jaeger v2 có giá trị khi người khác có thể tái dựng luồng dữ liệu và kiểm chứng kết luận mà không cần truy cập tùy tiện vào production. Hãy ghi chính xác phiên bản cùng image digest, cấu hình hiệu lực và revision đã triển khai; tạo bản cấu hình đã che bí mật nhưng giữ nguyên cấu trúc; cung cấp trace ID/span ID đã xác minh cùng timestamp và query scope; rồi liên kết log, metrics, Kubernetes events và timeline. Tách dữ kiện khỏi giả thuyết, bảo vệ báo cáo theo mức nhạy cảm và chỉ kết luận phục hồi khi một trace mới đi qua pipeline và được Jaeger Query tìm thấy.
