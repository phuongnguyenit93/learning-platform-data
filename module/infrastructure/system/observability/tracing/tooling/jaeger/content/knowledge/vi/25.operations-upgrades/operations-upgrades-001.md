# Quản lý cấu hình, phiên bản và thay đổi qua quy trình có thể tái hiện

## Mục tiêu và bối cảnh

Jaeger v2 là một dịch vụ quan sát có nhiều thành phần cấu hình: OTLP receivers, processors, storage extensions, exporters, Query service, health checks, internal telemetry và các biến môi trường. Khi triển khai trên nhiều môi trường hoặc nhiều cluster, chỉnh sửa thủ công từng Pod rất dễ tạo ra cấu hình lệch nhau. Một instance có thể dùng image mới nhưng ConfigMap cũ; một Query service có thể đọc storage backend khác với Collector; hoặc một lần nâng cấp có thể thay đổi hành vi của component mà không được phát hiện trước production.

Quản lý cấu hình và phiên bản cần bảo đảm mỗi lần triển khai có thể trả lời được bốn câu hỏi:

1. **Đang chạy phiên bản nào?** Image tag/digest, Jaeger release, phiên bản Collector components được đóng gói và phiên bản storage backend.
2. **Đang chạy cấu hình nào?** File cấu hình, biến môi trường, Secret references và checksum tương ứng.
3. **Thay đổi đã được kiểm tra ra sao?** Schema, startup, ingest, query, storage compatibility và khả năng rollback.
4. **Có thể tái hiện hoặc quay lại trạng thái trước không?** Manifest, config artifact, image digest và quy trình triển khai phải được lưu phiên bản.

Bài học này thuộc chương **Vận hành và nâng cấp** của module `OBSERVABILITY_TRACING_TOOLING_JAEGER`. Mục tiêu là áp dụng configuration-as-code, pin phiên bản, quản lý secret riêng, kiểm tra cấu hình trước khi rollout, triển khai theo giai đoạn, quan sát sau thay đổi và rollback có kiểm soát.

## Nguyên tắc quản lý cấu hình

### Cấu hình là một phần của release

Không thể xác định một bản Jaeger release chỉ bằng image tag. Hành vi thực tế còn phụ thuộc file YAML, biến môi trường, Secret, ConfigMap, flags của process và cấu hình backend. Một release có thể được nhận diện bằng tập hợp:

```text
Jaeger image digest
+ Jaeger configuration revision
+ Secret version references
+ Kubernetes manifests / Helm values
+ Storage backend compatibility state
+ Deployment parameters
```

Mỗi lần thay đổi một thành phần trong tập hợp này đều có thể làm thay đổi hành vi runtime. Hãy ghi nhận cấu hình và image cùng một release record để có thể tái hiện chính xác.

### Dùng configuration-as-code

Lưu cấu hình Jaeger và manifest triển khai trong Git hoặc hệ thống quản lý cấu hình có version history. Mỗi thay đổi đi qua review, kiểm tra và release process đã định nghĩa.

Một cấu trúc repository tham khảo:

```text
observability-jaeger/
  config/
    base/
      jaeger.yaml
    overlays/
      dev/
        values.yaml
      staging/
        values.yaml
      production/
        values.yaml
  kubernetes/
    base/
      deployment.yaml
      service.yaml
    overlays/
      dev/
      staging/
      production/
  policies/
    retention.md
    rollout.md
    rollback.md
  releases/
    release-record-template.yaml
```

Đây là cách tổ chức minh họa; có thể dùng Helm, Kustomize hoặc công cụ GitOps đang được tổ chức chuẩn hóa. Điều quan trọng là artifact đã render dùng để triển khai phải có thể truy ngược về revision nguồn.

### Tách cấu hình và secret

Cấu hình không bí mật như receiver port, pipeline, batch settings, storage backend name và log level có thể nằm trong file cấu hình/ConfigMap. Credentials, token, private key và password phải được quản lý qua Secret hoặc secret manager.

Ví dụ Jaeger v2 tham chiếu biến môi trường:

```yaml
extensions:
  jaeger_storage:
    backends:
      traces_backend:
        elasticsearch:
          server_urls:
            - ${env:ES_URL}
          auth:
            basic:
              username: ${env:ES_USERNAME}
              password: ${env:ES_PASSWORD}

  jaeger_query:
    storage:
      traces: traces_backend

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_backend
```

Giá trị thực được inject khi chạy. Không commit password vào Git, không đưa token vào command line argument hoặc URL. Nếu dùng Kubernetes Secret, kiểm soát RBAC và encryption-at-rest theo chính sách cluster; Secret object cũng cần được bảo vệ trong GitOps pipeline.

## Quản lý phiên bản Jaeger và dependency

### Pin image version

Không dùng tag thay đổi theo thời gian như `latest` trong production. Chọn Jaeger release cụ thể và ghi image digest trong manifest khi cần tính tái hiện mạnh hơn.

Ví dụ:

```yaml
containers:
  - name: jaeger
    image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
    imagePullPolicy: IfNotPresent
```

Trong môi trường release nghiêm ngặt, có thể pin digest:

```yaml
image: cr.jaegertracing.io/jaegertracing/jaeger@sha256:<approved-image-digest>
```

Digest trong ví dụ là placeholder; phải lấy digest đã xác minh từ registry của tổ chức. Tag giúp con người nhận biết release, còn digest xác định nội dung image bất biến. Lưu cả tag lẫn digest trong release record.

### Theo dõi phiên bản storage backend

Jaeger và storage backend là hai vòng đời có liên quan nhưng không đồng nhất. Một lần nâng Jaeger có thể yêu cầu thay đổi mapping, index template, schema hoặc cách tạo index; một lần nâng Elasticsearch/OpenSearch/Cassandra có thể thay đổi API, authentication hoặc hành vi query/write.

Trước khi nâng bất kỳ thành phần nào, kiểm tra:

- Phiên bản Jaeger hiện tại và phiên bản đích.
- Phiên bản Collector components được Jaeger release đóng gói.
- Storage backend version và compatibility requirements.
- Index template/mapping, index prefix và lifecycle policy.
- Authentication/TLS libraries và proxy/gateway.
- Helm chart/operator và Kubernetes API version nếu dùng.
- SDK/agent/OTLP client versions ở phía ứng dụng.

Không giả định Jaeger có thể tương thích với mọi phiên bản backend chỉ vì kết nối TCP thành công. Cần kiểm tra release notes và compatibility documentation của cả hai phía.

### Lưu release manifest

Mỗi release nên có record ghi nhận tối thiểu:

```yaml
release:
  name: jaeger-production-2026-12-09
  jaeger_version: 2.23.0
  image_digest: sha256:<approved-image-digest>
  config_revision: <git-commit-sha>
  deployment_revision: <git-commit-sha>
  secret_versions:
    storage_credentials: <secret-version-reference>
  storage:
    type: elasticsearch
    version: <approved-backend-version>
    index_prefix: jaeger-prod
  deployed_at: <timestamp>
  change_reference: <change-ticket>
```

Không ghi secret value vào release record. Chỉ ghi secret version/reference để có thể xác định credential version đã được inject.

## Quy trình thay đổi có thể tái hiện

Một thay đổi cấu hình nên đi qua cùng một chuỗi bước, bất kể chỉnh receiver, batch processor, storage, query, sampling hay internal telemetry.

```mermaid
flowchart TD
    A[Đề xuất thay đổi và mục tiêu] --> B[Commit config/manifests]
    B --> C[Review và kiểm tra schema]
    C --> D[Render artifact cho môi trường]
    D --> E[Deploy dev/staging]
    E --> F[Smoke test ingest, storage, query]
    F --> G{Kết quả đạt?}
    G -->|Không| H[Rollback staging và sửa change]
    G -->|Có| I[Approve production rollout]
    I --> J[Canary / rolling deployment]
    J --> K[Quan sát metrics, logs, traces]
    K --> L{SLO và dữ liệu ổn định?}
    L -->|Không| M[Rollback theo release record]
    L -->|Có| N[Đóng change và lưu evidence]
```

### 1. Mô tả mục tiêu và phạm vi

Change request cần mô tả:

- Vấn đề cần giải quyết hoặc lý do nâng cấp.
- Component bị ảnh hưởng: Collector, Query, Ingester, storage hoặc UI.
- Môi trường và cluster đích.
- Config fields/image/backend version sẽ thay đổi.
- Tác động dự kiến đến ingest rate, query latency, memory, storage và availability.
- Điều kiện thành công và điều kiện rollback.

Tránh change request kiểu “update Jaeger to latest”. Cần xác định release cụ thể, các khác biệt quan trọng và lý do chọn release đó.

### 2. Thay đổi trong Git

Tạo branch hoặc commit riêng cho một mục đích thay đổi. Giữ diff nhỏ để reviewer dễ nhận biết config nào thay đổi và vì sao. Không sửa trực tiếp Pod đang chạy như một phương pháp triển khai chính; thay đổi runtime không được ghi lại sẽ tạo configuration drift và khó tái hiện.

Review cần kiểm tra:

- YAML indentation và cấu trúc component.
- Receiver/exporter/extension có được khai báo và bật đúng nơi không.
- Tên backend mà storage exporter và Query tham chiếu có khớp không.
- Biến môi trường và Secret references có đầy đủ không.
- Port, endpoint, TLS và authentication có đúng môi trường không.
- Resource requests/limits và probe có phù hợp không.
- Có thay đổi retention hoặc sampling ảnh hưởng dữ liệu không.

### 3. Render cấu hình cuối cùng

Nếu dùng Helm/Kustomize, kiểm tra manifest đã render thay vì chỉ đọc values hoặc template. Đặc biệt, xác nhận image, args, ConfigMap name, Secret reference, Service selector, probe và environment variables.

Ví dụ với Helm:

```bash
helm template jaeger ./chart \
  --namespace observability \
  -f config/overlays/staging/values.yaml \
  > rendered-jaeger.yaml
```

Ví dụ với Kustomize:

```bash
kubectl kustomize kubernetes/overlays/staging \
  > rendered-jaeger.yaml
```

File render là artifact kiểm tra. Không commit output chứa secret đã render hoặc credential được nội suy trực tiếp. Với secret manager, xác nhận reference/permission riêng ở môi trường triển khai.

### 4. Kiểm tra cấu hình trước rollout

Chạy các kiểm tra phù hợp với toolchain:

```bash
kubectl apply --dry-run=server -f rendered-jaeger.yaml
```

Server-side dry run kiểm tra Kubernetes API schema và admission policy, nhưng không xác nhận Jaeger có parse được file cấu hình Collector-style bên trong ConfigMap. Cần thêm bước chạy image Jaeger đúng phiên bản với config candidate trong môi trường kiểm tra để phát hiện component không tồn tại, field sai hoặc extension chưa bật.

Ví dụ chạy Jaeger với file cấu hình candidate trong container kiểm thử:

```bash
docker run --rm \
  -v "$PWD/config/jaeger.yaml:/etc/jaeger/config.yaml:ro" \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  --config /etc/jaeger/config.yaml
```

Đây là smoke validation bằng binary thực của release đích; process có thể tiếp tục chạy nếu cấu hình hợp lệ, nên trong pipeline cần giới hạn thời gian và kiểm tra log startup/exit phù hợp. Nếu phiên bản có lệnh validation chuyên biệt, ưu tiên lệnh được release documentation công bố. Không coi `kubectl apply --dry-run` là config parser của Jaeger.

### 5. Kiểm tra ở staging

Staging nên gần production về cấu trúc pipeline, storage type, auth/TLS và version. Không nhất thiết có cùng quy mô, nhưng phải kiểm tra được compatibility và đường dữ liệu thực tế.

Smoke test tối thiểu:

1. Pod khởi động và startup probe thành công.
2. Readiness probe đưa Pod vào Service đúng lúc.
3. OTLP receiver lắng nghe đúng protocol/port.
4. Gửi trace thử nghiệm với trace ID đã biết.
5. Receiver accepted spans tăng.
6. Storage exporter ghi thành công và không có send failures kéo dài.
7. Query API/UI tìm được trace ID.
8. Query service, health endpoint và internal metrics hoạt động.
9. Kiểm tra log không có lỗi config/deprecation ngoài dự kiến.
10. Xác nhận retention/index policy vẫn tác động đúng dữ liệu.

Nếu change liên quan sampling, so sánh tỷ lệ trace giữ lại theo error/latency và kiểm tra các service trong cùng trace vẫn có context. Nếu change liên quan storage, kiểm tra write/read latency, mapping, index growth và lifecycle.

## Quản lý khác biệt giữa môi trường

### Dùng một cấu trúc, overlay theo môi trường

Giữ cấu trúc pipeline chung và chỉ thay giá trị cần thiết như endpoint, resource attributes, replica count, resource limits và storage credentials.

| Thuộc tính | Dev | Staging | Production |
|---|---|---|---|
| Jaeger version | Cùng release candidate hoặc release đang dùng | Bản sắp triển khai | Bản đã phê duyệt |
| Storage | Memory hoặc backend riêng nhỏ | Backend tương thích production | Backend bền vững, có backup/retention |
| Replica | 1 | Theo test topology | Theo HA/SLO |
| Sampling | Có thể cao để debug | Gần production | Theo policy production |
| Credentials | Secret dev | Secret staging | Secret production riêng |
| Resource limits | Nhỏ theo workload | Đại diện workload | Theo capacity plan |

Không để overlay staging dùng chung Secret hoặc index prefix production. Không dùng cùng credential admin cho cả ba môi trường.

### Tránh config drift

Các dấu hiệu drift:

- Pod cùng Deployment nhưng chạy ConfigMap revision khác nhau.
- Image tag không đồng nhất giữa replica.
- Một môi trường thiếu biến môi trường hoặc Secret key.
- Sửa trực tiếp bằng `kubectl edit` nhưng không cập nhật Git.
- Helm release và manifest GitOps không cùng revision.
- Query service và Collector dùng config storage khác nhau.

Giảm drift bằng cách:

- Quản lý manifest và config trong một nguồn chuẩn.
- Dùng ConfigMap/Secret versioned hoặc checksum annotation để trigger rollout khi nội dung đổi.
- Ghi image digest và config revision vào release record.
- Bật GitOps drift detection nếu nền tảng hỗ trợ.
- Định kỳ so sánh live manifest với desired state.
- Hạn chế quyền sửa trực tiếp production namespace.

Ví dụ checksum annotation trong Deployment:

```yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "<sha256-of-rendered-config>"
```

Khi nội dung ConfigMap thay đổi và checksum thay đổi, Pod template cũng thay đổi, khiến Deployment tạo rollout mới. Không đưa nội dung Secret vào annotation; nếu cần trigger khi Secret version thay đổi, dùng cơ chế version/reference hoặc secret controller phù hợp.

## Chiến lược nâng cấp Jaeger

### Đọc release notes và breaking changes

Trước khi nâng cấp:

1. Đọc release notes của Jaeger từ phiên bản hiện tại đến phiên bản đích.
2. Kiểm tra cấu hình component đã deprecated hoặc đổi schema.
3. Kiểm tra thay đổi default port, endpoint, health check, UI và Query API.
4. Kiểm tra Collector component compatibility và thay đổi internal telemetry.
5. Kiểm tra storage schema, index template, mapping và migration requirements.
6. Kiểm tra Kubernetes chart/operator version và API compatibility.
7. Xác định yêu cầu nâng cấp tuần tự nếu có; không nhảy phiên bản khi tài liệu yêu cầu intermediate release.

Không suy luận tương thích chỉ từ việc file YAML cũ parse thành công. Một field deprecated có thể bị bỏ qua, khiến cấu hình chạy nhưng behavior khác dự kiến. Cần đối chiếu log startup và behavior của component sau upgrade.

### Nâng cấp theo vai trò

Nếu triển khai tách Collector, Ingester và Query, có thể nâng từng role theo chiến lược tương thích đã xác nhận:

- Query có thể được nâng trước hoặc sau Collector tùy storage/API compatibility; kiểm tra release guidance.
- Collector cần kiểm tra receiver/exporter behavior, OTLP protocol và queue/retry.
- Ingester cần kiểm tra offset commit, replay semantics và storage write behavior.
- Storage backend cần nâng theo compatibility matrix riêng và có backup trước migration.

Không giả định mọi role có thể nâng độc lập nếu chúng dùng chung schema hoặc giao thức nội bộ. Với all-in-one, tất cả component cùng process nên rollback và rollout ảnh hưởng đồng thời ingest/query.

### Rolling update và canary

Với Deployment nhiều replica, rolling update có thể giảm downtime nhưng không tự bảo đảm zero data loss. Cần kiểm tra:

- `maxUnavailable` và `maxSurge`.
- PodDisruptionBudget nếu cần giới hạn gián đoạn.
- Readiness/startup probes.
- Graceful shutdown và termination grace period.
- OTLP client retry và exporter queue persistence semantics.
- Số replica còn lại có đủ capacity khi một Pod bị thay thế không.

Canary một replica hoặc một phần traffic có thể phát hiện lỗi trước khi rollout toàn bộ. Theo dõi accepted/refused spans, exporter failures, queue utilization, storage write latency, query latency và Pod restarts trong cửa sổ quan sát đã định.

Nếu collector dùng queue trong memory, restart Pod có thể làm mất dữ liệu đang chờ chưa được ghi. Nếu cần chịu restart, phải xác nhận persistent queue hoặc durable buffer (ví dụ Kafka) được cấu hình và hoạt động. Không tuyên bố rollout không mất dữ liệu chỉ dựa trên `maxSurge`.

## Quản lý thay đổi storage

Thay đổi storage có rủi ro cao hơn thay đổi UI hoặc log level vì ảnh hưởng dữ liệu đang lưu.

Trước thay đổi:

- Chụp snapshot/backup theo cơ chế backend và kiểm tra khả năng restore.
- Ghi nhận index prefix, index templates/mappings và lifecycle policies.
- Kiểm tra storage capacity và disk watermarks.
- Kiểm tra quyền đọc/ghi của Jaeger và TLS certificate.
- Xác định có cần migration/reindex hay không.
- Xác định Query cũ có thể đọc dữ liệu sau migration hay không.
- Chuẩn bị thời gian maintenance hoặc dual-write/read strategy nếu cần.

Không chạy migration destructive khi chưa có backup đã kiểm chứng. Nếu thay đổi index prefix, backend hoặc mapping, xác định rõ dữ liệu cũ được query trong thời gian chuyển đổi như thế nào và khi nào được retire.

### Thay đổi endpoint/credentials

Khi đổi endpoint hoặc credentials:

1. Tạo credentials mới với quyền tối thiểu.
2. Xác minh Jaeger có thể kết nối và đọc/ghi bằng credential mới trong staging.
3. Cập nhật Secret reference qua release pipeline.
4. Rollout theo thứ tự role phù hợp.
5. Xác minh exporter success và Query results.
6. Thu hồi credential cũ sau khi không còn workload dùng.

Không xoay vòng password bằng cách sửa Secret thủ công mà không ghi lại version. Nếu Secret update không tự trigger Pod restart hoặc process reload, phải có cơ chế rollout được kiểm soát.

## Rollback có kiểm soát

Rollback phải quay lại một tập hợp release đã biết, không chỉ đổi image tag về bản cũ. Release record cần trỏ tới image digest, config revision, manifest revision và Secret version/reference tương ứng.

Điều kiện kích hoạt rollback có thể gồm:

- Startup/readiness failures vượt ngưỡng.
- Exporter send failures hoặc refused spans tăng kéo dài.
- Query error rate hoặc P95/P99 latency vượt SLO.
- Storage write rejection, mapping errors hoặc cluster health suy giảm.
- Pod restart loop, OOMKilled hoặc CPU throttling bất thường.
- Data correctness issue như trace mới không query được.

Quy trình rollback:

1. Dừng rollout tiếp theo.
2. Ghi lại metrics/logs và revision hiện tại để giữ bằng chứng.
3. Chọn release trước đã được xác minh tương thích với storage hiện tại.
4. Rollback image, config và manifest như một đơn vị.
5. Không tự động rollback storage schema nếu migration đã thay đổi dữ liệu; cần quy trình backend-specific.
6. Kiểm tra Pod Ready, receiver accepted spans, exporter sent/failed spans và Query API.
7. Gửi trace thử nghiệm và xác nhận truy vấn được.
8. Ghi lại nguyên nhân, thời gian ảnh hưởng và dữ liệu có thể bị mất.

Rollback ứng dụng không phải lúc nào cũng đảo ngược được storage migration. Một số migration chỉ tương thích một chiều; trong trường hợp đó, có thể cần forward fix hoặc restore từ snapshot theo kế hoạch thay vì hạ backend version.

## Theo dõi sau mỗi thay đổi

Trong cửa sổ quan sát sau rollout, so sánh với baseline trước thay đổi:

| Nhóm | Tín hiệu | Câu hỏi |
|---|---|---|
| Availability | Pod Ready, restart count, health endpoint | Các replica có ổn định không? |
| Ingest | Receiver accepted/refused spans | Trace có được tiếp nhận bình thường không? |
| Processing | Processor drops, memory limiter, queue | Pipeline có bị nghẽn hoặc drop không? |
| Storage | Exporter sent/failed spans, write latency, backend health | Trace có được ghi thành công không? |
| Query | API error rate, P95/P99 latency | Trace mới và cũ có truy vấn được không? |
| Resource | CPU, memory, heap, disk, network | Có regression về tài nguyên không? |
| Correctness | Trace ID thử nghiệm, service/operation visibility | Dữ liệu có đầy đủ và đúng môi trường không? |

Đừng chỉ kiểm tra Pod chuyển sang Running. Running không đồng nghĩa Ready; Ready không đồng nghĩa storage ghi thành công; exporter success cũng chưa chứng minh Query có thể đọc trace. Smoke test phải đi qua ingest → storage → query.

## Runbook xử lý cấu hình sai sau rollout

1. Xác định revision/image digest đang chạy trên từng Pod.
2. Lấy ConfigMap/Secret reference và environment variables đã inject; không in secret value.
3. So sánh live Deployment/ConfigMap với artifact đã render từ Git.
4. Kiểm tra Jaeger startup logs để tìm field không hợp lệ, component không tồn tại hoặc field deprecated.
5. Kiểm tra health endpoint, receiver và pipeline metrics.
6. Gửi trace thử nghiệm qua OTLP và theo dõi receiver/exporter counters.
7. Kiểm tra storage write response và Query API bằng trace ID.
8. Nếu lỗi có phạm vi rộng, dừng rollout và rollback cả config/image về release đã biết.
9. Nếu lỗi do Secret/endpoint, sửa nguồn cấu hình và tạo revision mới; không sửa Pod riêng lẻ.
10. Lưu evidence, change reference và nguyên nhân gốc để cập nhật runbook.

## Checklist vận hành và nâng cấp

- [ ] Jaeger image được pin theo release cụ thể; production có digest đã xác minh.
- [ ] Config và Kubernetes manifests được quản lý bằng version control.
- [ ] Mỗi release ghi image digest, config revision, deployment revision và Secret references.
- [ ] Credentials nằm trong Secret/secret manager, không nằm trong Git hoặc release record.
- [ ] Config được render và kiểm tra theo đúng môi trường trước rollout.
- [ ] Kubernetes dry run và Jaeger startup/config validation được thực hiện riêng.
- [ ] Staging kiểm tra ingest, storage, query, health và internal telemetry.
- [ ] Release notes và compatibility của Jaeger, Collector components, storage và Kubernetes đã được xem xét.
- [ ] Storage migration có backup/restore và kế hoạch tương thích.
- [ ] Rollout có canary/rolling strategy, probes, capacity và graceful shutdown.
- [ ] Queue persistence/durable buffer được hiểu rõ trước khi tuyên bố không mất dữ liệu.
- [ ] Có baseline và cửa sổ quan sát sau rollout.
- [ ] Rollback bao gồm image, config và manifest; storage rollback được đánh giá riêng.
- [ ] Live state được so sánh với desired state để phát hiện config drift.
- [ ] Change record lưu evidence và kết quả sau triển khai.

## Ghi nhớ

Quản lý Jaeger bền vững cần xem image, cấu hình, Secret references, manifest Kubernetes và storage compatibility như một release thống nhất. Lưu cấu hình dưới dạng code, pin image theo version/digest, tách secret, render artifact cho từng môi trường và kiểm tra cả Kubernetes schema lẫn Jaeger config parser trước khi rollout.

Nâng cấp nên đi qua staging, smoke test ingest → storage → query, sau đó canary hoặc rolling deployment với baseline và điều kiện rollback rõ ràng. Rolling update không tự bảo đảm không mất span nếu exporter queue chỉ nằm trong memory. Storage migration cần backup và kế hoạch riêng; rollback ứng dụng không nhất thiết đảo ngược được schema/backend migration. Mỗi thay đổi phải có release record và evidence để có thể tái hiện, điều tra và khôi phục.

## Tài liệu tham khảo

- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu trúc cấu hình Collector-style, extensions, pipelines và biến môi trường.
- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): cách triển khai và vận hành Jaeger v2.
- [Jaeger v2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): cấu hình, đặc điểm và yêu cầu của storage backend.
- [Jaeger – Releases](https://github.com/jaegertracing/jaeger/releases): release notes và thay đổi giữa các phiên bản.
- [Kubernetes – Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rolling update, rollout status và rollback Deployment.
- [Kubernetes – ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/): quản lý cấu hình không bí mật.
- [Kubernetes – Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): quản lý dữ liệu nhạy cảm và Secret references.
- [Kubernetes – Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): startup, readiness và liveness trong rollout.
- [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/): receivers, processors, exporters, extensions và service pipelines.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): queue, retry, buffering và độ bền dữ liệu.
