# Đánh giá cấu hình nạp lúc khởi động so với cập nhật động

> **Chương:** Cấu hình và bí mật  
> **Học phần:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — so sánh các chiến lược triển khai Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu về downtime, tài nguyên và mức rủi ro. Người học thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt cấu hình được đọc một lần lúc khởi động với cấu hình được cập nhật khi process đang chạy.
2. Đánh giá ảnh hưởng của từng cách tới tính nhất quán, khả năng rollback, downtime, tài nguyên và độ phức tạp vận hành.
3. Chọn cấu hình nào nên cố định theo release, cấu hình nào có thể thay đổi động và cấu hình nào cần restart.
4. Thiết kế cơ chế reload có validation, atomic apply, versioning, audit và rollback.
5. Hiểu hành vi cập nhật ConfigMap, Secret, environment variable và mounted volume trên Kubernetes.
6. Xoay vòng secret/credential mà không làm gián đoạn kết nối đang hoạt động hoặc tạo khoảng trống xác thực.
7. Quản lý khác biệt cấu hình giữa stable và candidate trong Rolling Update, Blue-Green và Canary.
8. Thiết lập observability để biết instance nào đang dùng config version nào.
9. Xây dựng decision matrix và runbook cho thay đổi cấu hình production.

## 1. Vì sao cần phân biệt cấu hình nạp lúc khởi động và cập nhật động?

Một ứng dụng thường nhận cấu hình từ environment variable, file, ConfigMap, Secret, service discovery, remote configuration service hoặc feature flag platform. Tuy cùng được gọi là configuration, mỗi loại có vòng đời và cách cập nhật khác nhau.

Một số giá trị được đọc đúng một lần khi process khởi động, ví dụ:

- Port mà HTTP server bind.
- Số worker thread được tạo khi process start.
- Địa chỉ hoặc driver của một dependency chỉ khởi tạo một lần.
- Cấu trúc connection pool được tạo lúc startup.
- Module/plugin được nạp vào runtime.

Một số giá trị có thể thay đổi khi process đang chạy, ví dụ:

- Feature flag.
- Ngưỡng rate limit.
- Quy tắc định tuyến có thể reload.
- Danh sách tenant được bật tính năng.
- Mức log verbosity.
- Một số timeout hoặc policy nếu thư viện hỗ trợ cập nhật an toàn.

Nếu thay đổi giá trị startup-only mà không restart, process có thể tiếp tục dùng giá trị cũ dù file hoặc ConfigMap đã đổi. Ngược lại, nếu restart cho mọi thay đổi nhỏ, hệ thống phải chịu thêm rollout, readiness, connection drain và khả năng phát sinh lỗi khởi động.

Hai cách đều có giá trị. Quyết định đúng phụ thuộc vào semantics của cấu hình, khả năng thay đổi an toàn của component và yêu cầu nhất quán giữa các instance.

**Cập nhật nguồn cấu hình không đồng nghĩa ứng dụng đã áp dụng cấu hình mới.** Cần phân biệt ít nhất bốn thời điểm: nguồn được cập nhật, dữ liệu tới instance, ứng dụng xác thực thành công và ứng dụng thực sự chuyển sang dùng phiên bản mới.

## 2. Phân biệt ba lớp: nguồn, phân phối và áp dụng

Một quy trình cấu hình có ba lớp:

1. **Configuration source:** nơi lưu giá trị mong muốn, ví dụ Git, ConfigMap, Secret manager hoặc feature flag service.
2. **Delivery/distribution:** cách đưa cấu hình tới process, ví dụ environment variable, file mount, polling, watch stream hoặc push event.
3. **Application/reload:** cách ứng dụng parse, validate và thay cấu hình đang sử dụng.

Sơ đồ:

```mermaid
flowchart LR
    S[Configuration source] --> D[Delivery / distribution]
    D --> P[Parse and validate]
    P --> G{Valid and compatible?}
    G -->|No| O[Keep current config and report error]
    G -->|Yes| A[Atomic apply]
    A --> V[Expose active config version]
```

Ví dụ ConfigMap được cập nhật thành công chỉ chứng minh source đã đổi. Nếu ứng dụng đọc file đúng một lần lúc startup, nó vẫn dùng snapshot cũ. Nếu ứng dụng có watcher nhưng validation thất bại, nó nên giữ config đang chạy và báo lỗi thay vì áp dụng một phần.

### 2.1. Các mốc trạng thái nên theo dõi

| Mốc | Ý nghĩa | Bằng chứng |
|---|---|---|
| Published | Bản cấu hình mới được lưu | Config revision/version |
| Delivered | Instance đã nhận được dữ liệu | File/resource version hoặc fetch success |
| Validated | Ứng dụng parse và kiểm tra thành công | Validation result |
| Applied | Runtime đã chuyển sang cấu hình mới | Active config version |
| Converged | Các instance trong scope đã áp dụng version mong muốn | Fleet-level status |
| Retired | Version cũ không còn được sử dụng | Instance inventory và audit |

Không đánh dấu rollout cấu hình hoàn tất ngay khi API của ConfigMap/secret service trả về thành công. Cần xác nhận ứng dụng thực sự áp dụng.

## 3. Cấu hình nạp lúc khởi động (startup-loaded configuration)

### 3.1. Cách hoạt động

Khi process bắt đầu:

1. Runtime nhận environment variable, file mount hoặc tham số.
2. Ứng dụng đọc và parse cấu hình.
3. Validation kiểm tra kiểu, range, dependency và quan hệ giữa các field.
4. Các component được khởi tạo dựa trên snapshot cấu hình.
5. Process tiếp tục dùng snapshot đó cho tới lần khởi động tiếp theo.

Ví dụ pseudocode:

```text
config = load_config_from_environment_and_files()
validate(config)

database_pool = create_database_pool(config.database)
http_server = create_http_server(config.listen_address)
worker_pool = create_workers(config.worker_count)

start(http_server, worker_pool)
```

Nếu file cấu hình thay đổi sau bước load, các object đã tạo không tự đổi. Cần restart hoặc có cơ chế reload được thiết kế riêng.

### 3.2. Ưu điểm

- **Đơn giản:** cấu hình được đọc ở một thời điểm rõ ràng.
- **Dễ tái lập:** cùng image, config revision và dependency có thể tái tạo môi trường tương tự.
- **Ít trạng thái runtime:** không phải xử lý nhiều phiên bản config cùng lúc trong một process.
- **Validation sớm:** cấu hình sai có thể làm startup fail trước khi instance nhận traffic.
- **Phù hợp với cấu trúc khởi tạo:** các giá trị ảnh hưởng tới thread, listener, plugin hoặc connection pool thường cần khởi tạo lại.
- **Dễ gắn với release:** config revision có thể được ghi trong release manifest và triển khai cùng image.

### 3.3. Hạn chế

- Mọi thay đổi cần restart hoặc rollout lại.
- Có thể tạo reconnect, connection drain hoặc cache cold.
- Thay đổi nhỏ như log level cũng có thể cần deploy nếu không có kênh dynamic riêng.
- Nếu rollout chậm, fleet có thể chạy nhiều config version trong thời gian dài.
- Startup failure do config sai có thể làm rollout không đạt readiness.
- Restart đồng loạt có thể tạo tải đột biến lên database, secret manager hoặc downstream service.

### 3.4. Khi phù hợp

Startup-loaded phù hợp với giá trị:

- Ảnh hưởng cách process khởi tạo listener, thread, runtime module hoặc pool.
- Có yêu cầu release đồng bộ với binary.
- Ít thay đổi và có thể lên lịch rollout.
- Không thể áp dụng an toàn giữa lúc request đang chạy.
- Cần kiểm thử theo một config snapshot bất biến.
- Có khả năng thay đổi semantics hoặc security boundary.

Ví dụ: port bind, driver database, TLS listener setup, worker count cố định lúc start hoặc protocol implementation.

## 4. Cấu hình cập nhật động (dynamic configuration)

### 4.1. Cách hoạt động

Dynamic configuration cho phép process nhận một bản cấu hình mới mà không cần restart toàn bộ process. Ứng dụng thường:

1. Poll hoặc nhận event/watch từ nguồn.
2. Tải snapshot cấu hình mới.
3. Parse và validate toàn bộ snapshot.
4. Kiểm tra compatibility với runtime hiện tại.
5. Tạo object/resource mới nếu cần.
6. Atomically chuyển tham chiếu active config.
7. Giữ hoặc đóng tài nguyên cũ theo lifecycle.
8. Ghi lại version đã áp dụng.

Ví dụ:

```text
candidate = fetch_config_revision()

parsed = parse(candidate)
validate(parsed)

runtime_state = prepare_runtime_state(parsed)
atomic_swap(active_state, runtime_state)

record_applied_version(candidate.version)
```

Atomic swap ở đây có nghĩa request đang chạy có thể hoàn tất với snapshot cũ, còn request mới dùng snapshot mới. Không để một request đọc nửa field từ config cũ và nửa field từ config mới.

### 4.2. Ưu điểm

- Không cần restart process cho thay đổi được hỗ trợ.
- Giảm thời gian đưa policy/feature flag mới vào sử dụng.
- Có thể điều chỉnh rate limit, routing hoặc log level nhanh.
- Hữu ích cho các hệ thống có nhiều tenant hoặc nhiều policy thay đổi thường xuyên.
- Có thể rollback config bằng cách chuyển lại revision trước.
- Giảm số lần rollout image chỉ để thay đổi một giá trị runtime.

### 4.3. Hạn chế

- Phức tạp hơn: phải xử lý fetch, parse, validation, race, timeout và partial failure.
- Các instance có thể áp dụng config ở thời điểm khác nhau.
- Một số object không hỗ trợ thay đổi sau khi khởi tạo.
- Config mới có thể tương thích với process version này nhưng không tương thích với process version khác.
- Remote config service lỗi có thể khiến instance giữ config cũ lâu hơn dự kiến.
- Reload sai có thể ảnh hưởng tất cả request ngay lập tức.
- Cần observability và audit để biết instance đang dùng revision nào.

### 4.4. Khi phù hợp

Dynamic configuration phù hợp với giá trị có semantics rõ ràng và có thể thay đổi nguyên tử khi runtime đang hoạt động:

- Feature flags.
- Rate limit threshold.
- Routing weights và allowlist.
- Log level.
- Một số business rules.
- Ngưỡng retry hoặc circuit breaker nếu library hỗ trợ cập nhật an toàn.
- Tenant-level settings có schema và validation rõ.

Không nên đưa mọi cấu hình vào dynamic system chỉ vì có thể làm được. Cấu hình thay đổi runtime cần được thiết kế như một API có contract, version, validation và rollback.

## 5. So sánh startup-loaded và dynamic

| Tiêu chí | Startup-loaded | Dynamic reload |
|---|---|---|
| Thời điểm áp dụng | Khi process khởi động | Trong runtime sau khi validate |
| Cần restart | Có khi giá trị thay đổi | Không, nếu component hỗ trợ |
| Độ phức tạp code | Thường thấp hơn | Cao hơn |
| Tính nhất quán trong process | Một snapshot cho vòng đời process | Có thể có request cũ/mới đồng thời |
| Tính nhất quán giữa Pod | Theo rollout và readiness | Phụ thuộc tốc độ phân phối/convergence |
| Rollback | Rollback config rồi restart/rollout | Chuyển active revision về version trước |
| Rủi ro | Startup fail, rollout/restart impact | Partial apply, config skew, reload race |
| Observability | Release/config version lúc startup | Delivered và active version theo instance |
| Phù hợp | Listener, pool, runtime init | Flag, policy, threshold, routing |

Không có lựa chọn tốt tuyệt đối. Có thể dùng mô hình kết hợp: phần cấu hình khởi tạo được pin theo release; phần policy có thể reload được quản lý riêng với version và audit.

## 6. Phân loại cấu hình trước khi chọn cơ chế

Không nên quyết định chỉ dựa trên tên biến. Hãy hỏi cấu hình điều khiển hành vi nào và component nào phải được tái tạo khi giá trị đổi.

| Nhóm cấu hình | Ví dụ | Cách áp dụng thường phù hợp |
|---|---|---|
| Process bootstrap | Listen address, runtime mode, plugin list | Startup-loaded |
| Resource initialization | Worker/thread count, pool size | Startup hoặc reload có recreate component |
| Connection behavior | DB endpoint, TLS material, pool credentials | Cần lifecycle/rotation riêng; có thể dynamic nếu hỗ trợ |
| Business policy | Threshold, eligibility rule, limit | Dynamic nếu có validation/version |
| Feature exposure | Feature flag, tenant allowlist | Dynamic có audit và kill switch |
| Observability | Log level, sampling rate | Dynamic trong giới hạn an toàn |
| Security identity | Signing key, API credential, certificate | Secret rotation có overlap và expiry |
| Protocol/schema | Message format, API compatibility | Gắn với release/version; không đổi tùy tiện |
| Emergency control | Disable feature, reduce traffic | Dynamic kill switch có quyền và audit |

### 6.1. Cấu hình có quan hệ phụ thuộc

Một số field chỉ hợp lệ khi đi cùng nhau. Ví dụ:

- DB host, port, TLS mode và credential.
- Min/max connection pool size.
- Timeout, retry count và total request deadline.
- Rate limit threshold và burst capacity.
- Feature flag phụ thuộc schema mới.
- Certificate và private key cùng một cặp.

Không cập nhật từng field độc lập nếu chúng tạo thành một cấu hình logic. Publish một snapshot nhất quán hoặc một revision bundle.

### 6.2. Phân biệt config, secret và feature flag

- **Config:** giá trị vận hành hoặc business policy không nhất thiết bí mật.
- **Secret:** credential, private key, token hoặc dữ liệu cần bảo vệ.
- **Feature flag:** quyết định bật/tắt hành vi theo cohort, tenant hoặc thời điểm.

Feature flag thường là một dạng dynamic config, nhưng cần quản trị riêng vì có thể thay đổi exposure ngay cả khi code không đổi. Secret cần kiểm soát truy cập, rotation và audit chặt hơn config thông thường.

Không lưu secret trong ConfigMap hoặc file cấu hình công khai chỉ vì ứng dụng đang đọc file.

## 7. Environment variable, file và remote configuration

### 7.1. Environment variable

Environment variable thường được process nhận tại lúc start. Khi thay đổi environment của Pod/Deployment, process hiện tại không tự nhận giá trị mới; cần tạo process/Pod mới.

Ví dụ:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:v4
          env:
            - name: LOG_LEVEL
              value: "info"
            - name: MAX_CONNECTIONS
              value: "40"
```

Khi LOG_LEVEL hoặc MAX_CONNECTIONS đổi trong Pod template, Deployment tạo rollout mới theo strategy. Sửa trực tiếp environment của một container đang chạy không phải cách cập nhật cấu hình thông thường.

Ưu điểm của env var là đơn giản và tương thích rộng. Hạn chế là không có reload mặc định, khó biểu diễn cấu hình lồng nhau và có nguy cơ lộ giá trị nhạy cảm qua process inspection, diagnostic dump hoặc log nếu xử lý không cẩn thận.

### 7.2. File cấu hình

File phù hợp với cấu trúc lồng nhau, nhiều field và snapshot có version.

Ứng dụng có thể:

- Đọc một lần khi start.
- Poll modification/version.
- Watch thư mục/file.
- Nhận tín hiệu reload.
- Tải file mới rồi atomically đổi active snapshot.

Nếu file được cập nhật trực tiếp khi process đang đọc, ứng dụng có thể thấy file chưa ghi xong. Cách an toàn là ghi file mới hoàn chỉnh, validate, rồi atomic rename/swap theo semantics filesystem; cần kiểm thử cách volume mount thực tế hoạt động.

### 7.3. Remote configuration service

Remote service có thể cung cấp:

- Versioned configuration.
- Watch/stream notification.
- Polling với ETag/revision.
- Targeting theo environment/tenant/cohort.
- Approval, audit và rollback.
- Policy validation ở server.

Ứng dụng cần định nghĩa behavior khi remote service không truy cập được:

- Giữ last-known-good config.
- Không áp dụng snapshot chưa validate.
- Cảnh báo config stale theo ngưỡng.
- Không block mọi request chỉ vì config service tạm lỗi.
- Có startup fallback an toàn hoặc fail closed tùy loại cấu hình.

Với policy bảo mật, fail closed có thể cần thiết. Với log verbosity, giữ last-known-good thường phù hợp hơn. Không dùng một fallback policy cho mọi field.

## 8. Kubernetes ConfigMap và Secret

### 8.1. ConfigMap

ConfigMap lưu cấu hình không nhạy cảm. Có thể cung cấp cho Pod dưới dạng:

- Environment variable.
- File trong volume.
- Argument/command.
- API lookup từ ứng dụng hoặc controller.

Ví dụ volume mount:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-api-config
  namespace: production
data:
  app.yaml: |
    log_level: info
    request_timeout: 2s
    max_connections: 40
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:v4
          volumeMounts:
            - name: app-config
              mountPath: /etc/catalog
              readOnly: true
      volumes:
        - name: app-config
          configMap:
            name: catalog-api-config
```

ConfigMap volume được Kubernetes cập nhật theo cơ chế eventual propagation khi object đổi, nhưng ứng dụng vẫn cần reload file nếu muốn áp dụng động. Không giả định update API đồng nghĩa mọi process đã đọc version mới ngay lập tức.

### 8.2. Secret

Kubernetes Secret cung cấp dữ liệu nhạy cảm cho Pod. Secret có thể được mount thành file hoặc inject qua environment variable.

Lưu ý:

- Secret không tự động mã hóa trong mọi cấu hình cluster; cần bật encryption at rest phù hợp và kiểm soát quyền truy cập.
- Base64 trong YAML không phải encryption.
- Secret qua environment variable thường là snapshot lúc process start.
- Secret volume có thể được cập nhật theo cơ chế projection, nhưng process phải đọc lại file; cách ứng dụng giữ file descriptor có thể ảnh hưởng kết quả.
- Mount qua subPath không nhận cập nhật tự động như volume projection thông thường.
- Cần kiểm tra behavior cụ thể của CSI driver hoặc external secret integration đang dùng.

Không commit secret thật vào Git hoặc đưa giá trị secret vào ví dụ, log hay pipeline output.

### 8.3. ConfigMap/Secret update không tự restart Pod

Nếu ứng dụng chỉ đọc env var lúc startup, cập nhật ConfigMap/Secret không đổi env của process đang chạy. Cách thường dùng là đưa checksum/revision của config vào Pod template annotation để Deployment tạo rollout mới.

Ví dụ minh họa:

```yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "sha256-of-rendered-config"
```

Checksum phải được tính từ nội dung cấu hình đã render trong pipeline hoặc GitOps controller. Khi nội dung đổi, annotation đổi và Pod template đổi. Không hard-code checksum cố định.

### 8.4. Khi nào dùng volume reload, khi nào dùng rollout?

- Dùng volume reload nếu ứng dụng hỗ trợ parse, validate và apply động an toàn.
- Dùng Pod rollout nếu cấu hình chỉ đọc lúc startup hoặc component cần recreate.
- Dùng controller/operator nếu cần đồng bộ revision, restart và status giữa nhiều resource.
- Dùng external secret/CSI nếu tổ chức có hệ thống secret management tập trung; xác minh khả năng refresh và rotation của driver.

## 9. Thiết kế dynamic reload an toàn

### 9.1. Parse và validate toàn bộ snapshot

Không cập nhật field từng cái một khi parse. Hãy tải và validate toàn bộ snapshot:

- Kiểu dữ liệu.
- Required/optional field.
- Range và format.
- Cross-field constraint.
- Compatibility với application version.
- Reference tới dependency/secret.
- Policy và authorization.

Nếu một field bắt buộc sai, giữ cấu hình đang chạy và báo lỗi. Không áp dụng phần hợp lệ rồi bỏ phần còn lại nếu chúng có quan hệ logic.

### 9.2. Atomic apply

Mô hình an toàn:

1. Đọc revision mới.
2. Parse thành object bất biến.
3. Validate.
4. Chuẩn bị tài nguyên mới nếu cần.
5. Atomically đổi pointer/reference active.
6. Request đang chạy dùng snapshot cũ cho tới khi kết thúc.
7. Đóng tài nguyên cũ sau khi không còn consumer sử dụng.
8. Ghi applied revision.

Không mutate một object config dùng chung trong khi nhiều goroutine/thread đang đọc nếu không có synchronization rõ ràng.

### 9.3. Reload thất bại

Nếu reload thất bại:

- Giữ last-known-good.
- Ghi config revision và lý do validation/fetch fail.
- Tăng metric reload failure.
- Không lặp retry quá dày.
- Cảnh báo nếu active version quá cũ.
- Không log giá trị secret hoặc toàn bộ payload nhạy cảm.

Nếu cấu hình mới có thể làm lộ dữ liệu hoặc mở quyền trái phép, policy có thể yêu cầu fail closed cho feature/operation liên quan thay vì giữ hành vi cũ. Quyết định này phải được định nghĩa theo từng loại cấu hình.

### 9.4. Convergence giữa nhiều instance

Mỗi Pod có thể nhận revision ở thời điểm khác nhau. Cần có:

- Desired config revision.
- Delivered revision.
- Validated revision.
- Applied revision.
- Timestamp của lần apply.
- Trạng thái lỗi và last-known-good.
- Policy về maximum config skew.

Với thay đổi có thể gây lỗi nếu version skew, chỉ promote release khi đủ instance trong scope đã áp dụng revision tương thích. Có thể dùng staged rollout hoặc config targeting theo app version.

## 10. Tương thích cấu hình giữa application version cũ và mới

Trong Rolling Update hoặc Canary, stable và candidate có thể cùng đọc một nguồn cấu hình. Một field mới hoặc semantics mới có thể làm app cũ crash hoặc hiểu sai.

### 10.1. Version hóa schema cấu hình

Ví dụ:

```yaml
config_schema_version: 2
request:
  timeout: 2s
  retry:
    max_attempts: 3
features:
  new_search_path: false
```

Schema version giúp ứng dụng chọn decoder và validation phù hợp. Không tự động tăng version cho mọi thay đổi nhỏ nếu schema có compatibility rule; nhưng khi semantics không tương thích, cần version hóa hoặc cung cấp adapter.

### 10.2. Compatibility matrix

| Config revision | App v1 | App v2 | Cách xử lý |
|---|---|---|---|
| Config v1 | Đọc được | Đọc được nếu có adapter | Baseline |
| Config v2 chỉ thêm field optional | Đọc được nếu bỏ qua field lạ | Đọc được | Có thể coexist |
| Config v2 đổi kiểu/semantics field | Có thể lỗi hoặc hiểu sai | Đọc được | Tách revision hoặc rollout app trước |
| Config v3 xóa field cũ | Có thể lỗi | Đọc được | Chỉ phát hành sau khi hết app cũ |
| Config có flag bật code path mới | Có thể không hỗ trợ | Hỗ trợ | Target theo app version |

### 10.3. Quy trình đổi schema config

Một quy trình an toàn:

1. Phát hành app bridge có thể đọc config cũ và mới.
2. Đưa config mới nhưng giữ behavior cũ.
3. Xác minh mọi instance cần thiết đã hỗ trợ schema mới.
4. Bật behavior mới theo cohort/feature flag nếu phù hợp.
5. Quan sát metrics và compatibility.
6. Chỉ xóa field cũ sau khi hết app/worker cần field đó và rollback window kết thúc.

Không bật một flag có semantics mới trên config shared nếu stable chưa hỗ trợ. Config delivery nhanh không làm code compatibility tự xuất hiện.

## 11. Secret rotation và credential lifecycle

### 11.1. Vì sao rotation khác reload config thông thường?

Credential có thể được dùng bởi nhiều component đã khởi tạo:

- Database connection pool.
- HTTP client hoặc SDK.
- TLS listener.
- Message broker connection.
- Signed token verifier.
- External API client.

Thay file secret không nhất thiết thay credential đã được copy vào memory hoặc dùng để tạo connection hiện tại. Có thể cần recreate pool/client hoặc cho connection cũ kết thúc.

### 11.2. Rotation có overlap

Một quy trình rotation thường có các giai đoạn:

1. Tạo credential mới với quyền tương đương và thời hạn phù hợp.
2. Cấp credential mới cho ứng dụng.
3. Reload hoặc rollout để instance bắt đầu dùng credential mới.
4. Xác minh authentication mới thành công trên toàn fleet.
5. Theo dõi connection/client cũ được thay thế.
6. Thu hồi credential cũ sau khi không còn consumer dùng.
7. Xác nhận audit và policy rotation hoàn tất.

Sơ đồ:

```mermaid
flowchart TD
    A[Credential cũ đang hoạt động] --> B[Tạo credential mới]
    B --> C[Phân phối credential mới]
    C --> D[Instance reload hoặc rollout]
    D --> E{Toàn fleet dùng credential mới?}
    E -->|Chưa| F[Giữ cả hai credential và điều tra]
    F --> D
    E -->|Rồi| G[Drain connection cũ]
    G --> H[Thu hồi credential cũ]
    H --> I[Theo dõi hậu rotation]
```

Nếu provider không hỗ trợ hai credential đồng thời, cần kế hoạch đặc thù như maintenance window, dual principal, proxy credential hoặc thay đổi theo service. Không thu hồi credential cũ trước khi xác nhận ứng dụng đã chuyển.

### 11.3. TLS certificate rotation

TLS certificate có thêm các vấn đề:

- Certificate chain và trust bundle.
- Private key/certificate phải là một cặp.
- Listener có thể cần reload hoặc restart.
- Client connection hiện tại có thể tiếp tục dùng session/TLS context cũ.
- Client mới cần tin CA/certificate mới.
- Certificate overlap và expiry phải được theo dõi.

Nếu thay CA, thường cần giai đoạn trust cả CA cũ và mới trước khi chuyển certificate, sau đó mới loại bỏ trust cũ. Không xóa trust anchor cũ trước khi mọi client đã chuyển.

### 11.4. Không log secret khi reload

Log chỉ nên ghi metadata:

- Secret reference/version.
- Rotation operation ID.
- Instance ID/release ID.
- Success/failure.
- Loại credential và thời gian áp dụng.

Không log secret value, token, private key, connection string chứa password hoặc header Authorization.

## 12. Rollback cấu hình

### 12.1. Rollback dynamic config

Nếu config revision mới gây lỗi:

1. Xác định revision đã áp dụng và phạm vi instance.
2. Chuyển desired revision về last-known-good.
3. Xác nhận instance nhận và apply revision rollback.
4. Theo dõi convergence và health.
5. Giữ audit record của revision lỗi và rollback.
6. Điều tra tại sao validation hoặc test không phát hiện.

Rollback config chỉ an toàn nếu version cũ còn tương thích với application version đang chạy và state đã tạo bởi config mới.

### 12.2. Rollback startup-loaded config

Nếu cấu hình được nạp lúc startup:

1. Revert config revision hoặc release manifest.
2. Tạo rollout mới để Pod khởi động với config cũ.
3. Theo dõi readiness, connection drain và capacity.
4. Xác nhận mọi Pod đã chạy config version mong muốn.
5. Kiểm tra state/data tạo ra trong thời gian config mới có tương thích không.

Không chỉ revert ConfigMap rồi kết luận xong nếu process chưa restart.

### 12.3. Rollback có thể không đảo ngược state

Một config có thể kích hoạt hành động có side effect:

- Bật migration hoặc background job.
- Thay đổi routing khiến event được gửi sang hệ thống khác.
- Bật feature tạo dữ liệu schema mới.
- Thay đổi retention hoặc xóa cache.
- Thay đổi quyền hoặc thu hồi credential.

Revert config không tự đảo ngược những side effect này. Cần compensation, migration ngược hoặc forward fix theo runbook.

## 13. Phối hợp cấu hình với Recreate, Rolling Update, Blue-Green và Canary

### 13.1. Recreate

Recreate dừng phiên bản cũ trước khi phiên bản mới hoạt động. Cấu hình startup-loaded có thể được cập nhật cùng lúc với image, nhưng cần chấp nhận downtime và kiểm tra startup. Nếu config sai, service có thể không trở lại Ready.

Nên:

- Validate config trước khi dừng phiên bản cũ.
- Pin config revision vào release manifest.
- Kiểm tra dependency/secret tồn tại.
- Có rollback artifact và config cũ.
- Xác nhận process mới thực sự áp dụng config version mong muốn.

### 13.2. Rolling Update

Old và new Pod có thể cùng tồn tại. Cần bảo đảm:

- Config mới vẫn đọc được bởi Pod cũ nếu nguồn shared.
- Không xóa field cũ khi Pod cũ còn chạy.
- Dynamic config không bật code path candidate trên stable.
- Config snapshot gắn với app version hoặc cohort khi semantics khác.
- Rollout config và rollout image có thứ tự tương thích.
- Readiness phản ánh config bắt buộc đã được load và validate.

Nếu đổi config shared trước khi rollout app bridge, Pod cũ có thể crash loop. Nếu đổi app trước khi config mới sẵn sàng, Pod mới có thể không Ready.

### 13.3. Blue-Green

Blue và Green có thể dùng cùng config source hoặc hai revision riêng. Chọn rõ:

- Blue giữ config cũ để rollback hay cùng nhận dynamic update?
- Green cần config mới ngay từ lúc start?
- Config shared có thể thay đổi behavior của Blue ngoài ý muốn không?
- Feature flag có target theo deployment color/version không?
- Khi rollback traffic về Blue, Blue có thể đọc state/config do Green tạo không?

Với release cần rollback nhanh, giữ Blue ở config snapshot đã kiểm thử có thể dễ dự đoán hơn. Nhưng phải xác nhận state/data do Green ghi vẫn tương thích.

### 13.4. Canary

Canary thường cần config có scope theo candidate/cohort:

- Candidate có thể dùng feature flag riêng.
- Routing weight cần gắn release ID.
- Config mới không nên bật trên stable ngoài dự kiến.
- Dynamic policy phải hỗ trợ target theo app version hoặc cohort.
- Theo dõi applied config version cùng application version.
- Khi rollback, tắt exposure và revert config liên quan theo thứ tự an toàn.

Một config dynamic dùng chung có thể làm 100% Pod đổi behavior dù chỉ 5% traffic được route vào candidate. Đây là lỗi tách biệt config scope với traffic scope.

## 14. Observability cho configuration lifecycle

Theo dõi cả nguồn cấu hình và trạng thái runtime:

| Metric/event | Ý nghĩa |
|---|---|
| Desired config revision | Version nguồn mong muốn |
| Delivered revision | Version instance đã nhận |
| Active/applied revision | Version process đang dùng |
| Config age | Thời gian kể từ lần apply gần nhất |
| Reload success/failure | Kết quả reload |
| Validation error count | Cấu hình bị từ chối vì lý do nào |
| Fleet convergence | Tỷ lệ instance đã apply desired revision |
| Config skew | Số version config đang cùng tồn tại |
| Restart due to config | Số Pod restart do thay đổi cấu hình |
| Secret rotation status | Instance đã dùng credential mới tới đâu |
| Credential expiry | Thời gian còn lại trước khi secret/certificate hết hạn |
| Last-known-good revision | Version dự phòng đang giữ |
| Config fetch latency/error | Sức khỏe config service |
| Rollback count | Số lần quay lại revision trước |

### 14.1. Log an toàn

Có thể ghi:

```json
{
  "service": "catalog-api",
  "instance": "catalog-api-7c8d9",
  "app_version": "v4.2.0",
  "config_revision": "cfg-184",
  "config_schema_version": 2,
  "event": "config_applied",
  "result": "success"
}
```

Không ghi giá trị secret hoặc toàn bộ cấu hình nếu nó có thể chứa thông tin nhạy cảm. Chỉ ghi field name/reason cần thiết để điều tra.

### 14.2. Alert hữu ích

- Fleet không converge trong thời gian cho phép.
- Một số Pod đang dùng config revision cũ quá lâu.
- Reload failure tăng đột biến.
- Config fetch service không truy cập được.
- Validation error sau publish.
- Secret/certificate sắp hết hạn.
- Credential cũ vẫn được dùng sau rotation deadline.
- Config skew giữa stable/candidate vượt compatibility policy.
- Config mới làm error/latency/business metric vượt guardrail.

### 14.3. Tránh cardinality và lộ dữ liệu

Không đưa raw config value, user ID, token hoặc toàn bộ config JSON vào metric label. Dùng revision ID hoặc loại config có cardinality giới hạn. Với tenant targeting, cân nhắc log có kiểm soát thay vì label tenant trên mọi metric.

## 15. Ví dụ thực hành: đổi request timeout và xoay database credential

### 15.1. Bối cảnh

Catalog API chạy 6 Pod. Cấu hình hiện tại:

- Request timeout 2 giây.
- Database pool tối đa 40 connection mỗi Pod.
- Database credential A.
- Feature flag new_catalog_query đang tắt.

Đợt phát hành cần tăng request timeout lên 2,5 giây, bật query path mới cho 10% tenant và xoay credential sang B.

### 15.2. Phân loại thay đổi

| Thay đổi | Loại | Cách áp dụng |
|---|---|---|
| Request timeout | Runtime policy nếu middleware hỗ trợ reload | Dynamic snapshot |
| Pool size | Có thể yêu cầu recreate pool | Reload có drain hoặc startup rollout |
| Credential database | Secret rotation | Overlap A/B, recreate connection pool |
| Feature flag | Dynamic targeting | Bật theo cohort |
| Driver/database endpoint | Bootstrap/dependency init | Startup-loaded hoặc rollout |

Không gom tất cả thành một file rồi reload mù quáng. Mỗi thành phần có lifecycle riêng.

### 15.3. Trình tự

1. Xác minh database hỗ trợ credential A và B cùng tồn tại.
2. Tạo credential B với quyền tối thiểu tương đương.
3. Cấp Secret reference/version B cho candidate.
4. Triển khai app bridge hỗ trợ credential rotation và config schema mới.
5. Xác nhận candidate có thể tạo connection mới bằng B.
6. Giữ các connection dùng A trong lúc drain pool theo policy.
7. Đặt request timeout mới dưới giới hạn deadline của upstream/client.
8. Bật feature flag cho 10% tenant đã chọn ổn định.
9. Theo dõi query latency, error, DB connection count và business result.
10. Nếu guardrail đạt, mở rộng cohort theo từng bước.
11. Khi toàn fleet không còn dùng A, thu hồi A.
12. Nếu candidate lỗi, tắt flag/revert timeout và rollback app/config theo compatibility matrix.

### 15.4. Tiêu chí dừng

Pause hoặc rollback nếu:

- Candidate không kết nối được bằng B.
- Connection pool tạo spike hoặc không giải phóng connection A.
- Config version không converge.
- Query path mới làm sai kết quả hoặc tăng lỗi.
- Request timeout vượt end-to-end deadline.
- Stable nhận nhầm feature flag của candidate.
- Credential A bị thu hồi khi vẫn còn instance sử dụng.

## 16. Các lỗi thường gặp

1. **Sửa ConfigMap rồi nghĩ process đã đổi config.** Process có thể chỉ đọc lúc startup; kiểm tra active revision hoặc restart.
2. **Dùng env var cho dynamic update.** Environment của process đang chạy không tự thay đổi; dùng reload channel hoặc rollout.
3. **Watch file rồi mutate config từng field.** Request có thể thấy trạng thái nửa cũ nửa mới; validate snapshot và atomic swap.
4. **Áp dụng config mới trước khi kiểm tra.** Một giá trị sai có thể làm toàn fleet lỗi; validate trước và giữ last-known-good.
5. **Không phân biệt delivered và applied.** File đã cập nhật nhưng process chưa reload; theo dõi active version.
6. **Dùng ConfigMap chứa password.** ConfigMap không dành cho secret; chuyển sang Secret manager phù hợp.
7. **Cho rằng Secret base64 là mã hóa.** Base64 chỉ là encoding; bật encryption at rest và RBAC.
8. **Dùng subPath rồi chờ file tự cập nhật.** Mount subPath không nhận update như volume projection thông thường; chọn cách mount phù hợp.
9. **Reload certificate nhưng không recreate TLS context.** Listener vẫn dùng key/cert cũ; kiểm tra lifecycle của TLS stack.
10. **Thu hồi credential cũ ngay sau khi publish credential mới.** Pool/connection cũ vẫn dùng credential A; xác minh fleet và drain connection trước.
11. **Config shared bật behavior candidate cho stable.** Tách scope theo app version/cohort và giữ compatibility.
12. **Không version hóa config schema.** App cũ có thể hiểu sai field mới; có schema version và compatibility matrix.
13. **Remote config service lỗi làm app fail mọi request.** Định nghĩa last-known-good/fail-closed theo loại config.
14. **Retry fetch/reload quá dày.** Tạo tải và log storm; dùng backoff, jitter và giới hạn retry.
15. **Không có rollback cho dynamic config.** Revision lỗi lan nhanh; giữ revision trước và hỗ trợ revert có audit.
16. **Chỉ rollback file nhưng quên side effect.** Job, routing hoặc data đã thay đổi; cần compensation/runbook riêng.
17. **Không theo dõi config skew giữa Pod.** Fleet chạy nhiều policy khác nhau lâu hơn dự kiến; đặt convergence deadline và alert.
18. **Để feature flag tồn tại vô hạn.** Tăng nhánh code và khó biết behavior mặc định; có owner, expiry và cleanup plan.

## 17. Checklist chọn cơ chế cập nhật cấu hình

| Câu hỏi | Nếu câu trả lời là có | Hướng xử lý thường phù hợp |
|---|---|---|
| Giá trị ảnh hưởng listener/thread/plugin lúc start? | Runtime object cần khởi tạo lại | Startup-loaded + rollout |
| Component hỗ trợ thay đổi nguyên tử? | Có API reload an toàn | Dynamic config |
| Request đang chạy có thể dùng snapshot cũ? | Có | Atomic snapshot swap |
| Các field cần thay cùng nhau? | Có | Versioned config bundle |
| App cũ có thể đọc schema mới? | Không | Tách revision/rollout app trước |
| Config có chứa credential? | Có | Secret manager và rotation workflow |
| Credential đang được dùng bởi connection pool? | Có | Overlap, recreate/drain pool, xác nhận rồi revoke |
| Cần đổi behavior theo tenant/cohort? | Có | Dynamic targeting/feature flag |
| Config service có thể unavailable? | Có | Last-known-good hoặc fail-closed theo policy |
| Cần rollback nhanh? | Có | Versioned revision và audited revert |
| Có nhiều Pod cần cùng áp dụng? | Có | Fleet convergence và skew guardrail |
| Thay đổi có side effect? | Có | Runbook compensation/forward recovery |

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao cập nhật environment variable trong Deployment không đổi giá trị bên trong process đang chạy?

*Gợi ý trả lời:* Environment variable được process nhận khi khởi động. Thay Pod template tạo process mới; process cũ không tự nhận environment mới.

**Câu 2.** ConfigMap volume đã cập nhật nhưng ứng dụng vẫn dùng giá trị cũ. Có thể do đâu?

*Gợi ý trả lời:* Kubernetes đã phân phối file nhưng ứng dụng chỉ đọc lúc startup hoặc watcher không hoạt động. Cần kiểm tra delivered và applied revision.

**Câu 3.** Vì sao dynamic reload nên dùng snapshot và atomic swap?

*Gợi ý trả lời:* Để request không thấy cấu hình nửa cũ nửa mới. Snapshot được validate toàn bộ rồi thay tham chiếu active trong một bước.

**Câu 4.** Khi nào nên chọn startup-loaded thay vì dynamic?

*Gợi ý trả lời:* Khi giá trị ảnh hưởng listener, thread, plugin, pool hoặc component cần recreate; khi semantics cần gắn với release và không thể thay an toàn giữa runtime.

**Câu 5.** Vì sao không nên revoke credential cũ ngay sau khi publish credential mới?

*Gợi ý trả lời:* Một số instance hoặc connection pool vẫn dùng credential cũ. Cần overlap, reload/rollout, xác nhận toàn fleet và drain connection trước revoke.

**Câu 6.** Secret được mount dưới dạng volume có tự làm ứng dụng dùng giá trị mới không?

*Gợi ý trả lời:* Không. Volume projection có thể cập nhật file theo cơ chế của Kubernetes/driver, nhưng process phải đọc lại và áp dụng. Mount subPath có behavior khác.

**Câu 7.** Vì sao một config dynamic shared có thể phá Canary 5%?

*Gợi ý trả lời:* Nếu thay đổi được áp dụng trên tất cả Pod, 100% fleet có thể đổi behavior dù chỉ 5% traffic được route tới candidate. Cần scope config theo version/cohort.

**Câu 8.** Khi rollback config, vì sao cần kiểm tra side effect?

*Gợi ý trả lời:* Config mới có thể đã kích hoạt job, routing, migration hoặc thay đổi dữ liệu. Revert giá trị không tự đảo ngược hành động đã xảy ra.

## Kết luận

Startup-loaded và dynamic configuration giải quyết hai nhu cầu khác nhau. Startup-loaded phù hợp với giá trị điều khiển cách process khởi tạo và cần gắn chặt với release; dynamic reload phù hợp với policy có thể thay đổi an toàn trong runtime, nhưng đòi hỏi versioning, validation, atomic apply, convergence và rollback.

Hãy phân loại từng field theo lifecycle thay vì chọn một cơ chế cho toàn bộ file cấu hình. Với Kubernetes, nhớ rằng ConfigMap/Secret được cập nhật không có nghĩa process đã áp dụng; environment variable cần process mới, còn mounted file cần ứng dụng reload đúng cách. Secret rotation cần overlap credential, chuyển toàn fleet, drain resource cũ rồi mới revoke. Trong mọi chiến lược rollout, theo dõi application version cùng active config revision để tránh config skew và bảo đảm stable/candidate chỉ nhận behavior đã được kiểm thử.

