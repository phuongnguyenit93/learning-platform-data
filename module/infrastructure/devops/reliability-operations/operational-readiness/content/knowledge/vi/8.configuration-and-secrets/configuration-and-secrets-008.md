# Xác định tham số có thể đổi khi chạy và tham số cần khởi động lại

Một dịch vụ production thường có nhiều tham số điều khiển hành vi: endpoint của dependency, timeout, giới hạn kết nối, mức log, feature flag, ngưỡng retry, kích thước cache, cổng lắng nghe và thông tin xác thực. Một số tham số có thể thay đổi khi tiến trình đang chạy; một số chỉ được đọc lúc khởi động; một số có thể cập nhật ở nguồn cấu hình nhưng chỉ có hiệu lực sau khi ứng dụng reload hoặc restart. Nếu nhóm không phân biệt rõ các trường hợp này, thay đổi có thể không có tác dụng, chỉ áp dụng trên một phần replica hoặc gây gián đoạn ngoài dự kiến.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, quản lý cấu hình và bí mật là một phần của khả năng vận hành an toàn. Bài học này hướng dẫn cách phân loại tham số theo vòng đời tiêu thụ, xác định cơ chế cập nhật thực tế, quản lý thứ tự ưu tiên nguồn cấu hình, kiểm tra thay đổi trên nhiều replica, xử lý secret rotation và xây dựng bằng chứng trước Operational Readiness Review (ORR). Mục tiêu là để đội vận hành biết tham số nào có thể điều chỉnh ngay, tham số nào cần reload/restart, ai có quyền thay đổi và cách xác minh hệ thống đã nhận đúng giá trị.

## 1. Vì sao cần phân loại tham số cấu hình?

Không phải mọi thay đổi cấu hình đều có cùng cách áp dụng. Ví dụ:

- Thay mức log từ `INFO` sang `DEBUG` có thể được ứng dụng hỗ trợ cập nhật ngay qua API quản trị.
- Thay một feature flag có thể được phân phối qua config service và áp dụng mà không restart.
- Thay biến môi trường của container thường cần tạo container/pod mới vì tiến trình hiện tại đã nhận môi trường tại thời điểm khởi chạy.
- Thay cổng lắng nghe hoặc kích thước heap của JVM thường cần khởi động lại tiến trình.
- Thay certificate trong secret store chỉ có tác dụng nếu proxy/ứng dụng có cơ chế đọc lại certificate và reload TLS context.

Một giá trị mới xuất hiện trong Git, ConfigMap hoặc secret manager không đồng nghĩa tiến trình đang chạy đã sử dụng nó. Cần phân biệt ít nhất bốn trạng thái:

1. **Đã lưu (stored):** nguồn cấu hình đã chứa giá trị mới.
2. **Đã phân phối (delivered):** giá trị mới đã đến host, container, pod hoặc agent tiêu thụ.
3. **Đã nạp (loaded):** ứng dụng đã đọc và chấp nhận giá trị mới.
4. **Đã có hiệu lực (effective):** hành vi runtime thực sự phản ánh giá trị mới.

```mermaid
flowchart LR
    A[Thay đổi nguồn cấu hình] --> B[Phân phối đến workload]
    B --> C{Cơ chế áp dụng?}
    C -->|Hot reload| D[Ứng dụng nạp trực tiếp]
    C -->|Refresh có kiểm soát| E[Refresh component/context]
    C -->|Startup-only| F[Rolling restart / recreate]
    D --> G[Kiểm tra giá trị hiệu lực]
    E --> G
    F --> G
    G --> H{Hành vi đúng trên mọi replica?}
    H -->|Có| I[Đóng thay đổi và lưu bằng chứng]
    H -->|Không| J[Rollback hoặc tiếp tục xử lý]
```

Điều kiện quan trọng nhất là phải biết ứng dụng thực sự tiêu thụ cấu hình bằng cách nào. Không thể suy ra khả năng hot reload chỉ từ việc giá trị nằm trong file YAML, environment variable hoặc secret store.

## 2. Ba nhóm tham số theo cách áp dụng

### 2.1. Runtime-dynamic: có thể thay đổi khi chạy

Tham số runtime-dynamic được ứng dụng thiết kế để cập nhật khi tiến trình đang hoạt động. Cơ chế có thể là đọc từ config service mỗi lần xử lý, nhận sự kiện thay đổi, theo dõi file, gọi API quản trị hoặc cập nhật một cấu trúc dữ liệu thread-safe trong bộ nhớ.

Ví dụ thường gặp:

- Feature flag hoặc tỷ lệ rollout.
- Mức log cho một package/component.
- Ngưỡng nghiệp vụ hoặc rule định tuyến được thiết kế để thay đổi trực tiếp.
- Một số timeout, retry limit hoặc rate limit có API cập nhật an toàn.
- Một số tham số cache có thể điều chỉnh nếu cache implementation hỗ trợ.

Runtime-dynamic không có nghĩa thay đổi luôn tức thời hoặc không rủi ro. Cần biết độ trễ phân phối, cách xử lý giá trị không hợp lệ, tính nguyên tử của cập nhật và cách đồng bộ giữa các replica.

### 2.2. Refresh/reload-required: cần nạp lại component hoặc cấu hình

Nhóm này không nhất thiết phải restart toàn bộ tiến trình nhưng cần một thao tác reload hoặc refresh được ứng dụng/nền tảng hỗ trợ. Ví dụ:

- Reload cấu hình reverse proxy hoặc web server.
- Nạp lại TLS certificate/trust bundle khi runtime hỗ trợ reload.
- Cập nhật cấu hình logging qua management interface.
- Refresh một số bean, connection factory hoặc client cấu hình động.
- Reload routing table, policy hoặc danh sách endpoint từ nguồn cấu hình.

Phải xác định chính xác phạm vi reload: một listener, một client, một component hay toàn bộ application context. Một thao tác refresh có thể làm mất connection pool, tạo lại client hoặc gây khoảng thời gian gián đoạn. Cần kiểm tra hành vi và tác động trước khi đưa vào runbook.

### 2.3. Startup-only: cần khởi động lại tiến trình hoặc workload

Startup-only là tham số được đọc khi process khởi chạy và không có cơ chế cập nhật an toàn trong lúc chạy. Thay đổi nguồn cấu hình chỉ có hiệu lực với process mới.

Ví dụ thường gặp:

- Biến môi trường được process đọc lúc start.
- JVM startup options như heap size hoặc một số GC flags.
- Cổng bind/listen, địa chỉ bind hoặc cấu hình socket khởi tạo ban đầu.
- Một số cấu hình thread pool, native library hoặc runtime subsystem chỉ khởi tạo một lần.
- Các tham số bootstrap xác định profile, module hoặc provider được nạp khi start.
- Cấu hình volume mount, service account hoặc security context của pod.

Startup-only thường yêu cầu recreate container/pod hoặc rolling restart. Nếu nhiều replica cùng phục vụ traffic, cần có readiness probe, capacity dự phòng, disruption budget và cách rollback phù hợp để tránh gián đoạn.

### 2.4. Bảng so sánh

| Nhóm | Khi nào có hiệu lực? | Thao tác thường cần | Câu hỏi xác minh |
|---|---|---|---|
| Runtime-dynamic | Sau khi ứng dụng nhận và áp dụng cập nhật. | Push event, polling, API quản trị hoặc watcher. | Replica nào đã nhận? Giá trị hiệu lực được quan sát ở đâu? |
| Refresh/reload-required | Sau khi component hoặc cấu hình được nạp lại. | Reload, refresh context, cập nhật listener/client. | Reload có tạo lại tài nguyên hoặc gây gián đoạn không? |
| Startup-only | Khi process/workload mới khởi chạy. | Restart, recreate hoặc rolling deployment. | Có đủ capacity và readiness để thay process an toàn không? |
| Không thể thay an toàn khi đang phục vụ | Chỉ có hiệu lực sau migration hoặc thay đổi kiến trúc. | Maintenance window, migration, staged rollout. | Có tương thích ngược, backup và phương án phục hồi không? |

Một số tham số có thể thuộc nhóm khác nhau tùy framework, thư viện và cách tích hợp. Ví dụ, database connection pool size có thể điều chỉnh động nếu pool hỗ trợ; nhưng đổi database endpoint có thể cần tạo lại connection factory hoặc restart ứng dụng. Phân loại phải dựa trên triển khai thực tế của dịch vụ.

## 3. Phân loại theo hành vi tiêu thụ, không chỉ theo định dạng

Định dạng lưu trữ không quyết định thời điểm tham số có hiệu lực. Cùng một giá trị `DATABASE_URL` có thể được đọc từ environment variable lúc startup, từ file được watcher theo dõi hoặc từ config service khi tạo connection mới. Ba cách này có hành vi khác nhau.

| Nguồn / cách cung cấp | Hành vi thường gặp | Điều cần xác minh |
|---|---|---|
| Environment variable | Process thường nhận giá trị khi khởi chạy. | Thay env của workload thường cần recreate/restart process. |
| Command-line argument | Được process nhận lúc start. | Thay argument cần tạo process mới. |
| Config file | Có thể đọc một lần hoặc theo dõi thay đổi. | Ứng dụng có watcher/reload? File mount có cập nhật? |
| Kubernetes ConfigMap qua env | Giá trị được đưa vào environment khi container tạo. | Pod mới mới nhận giá trị env mới. |
| Kubernetes ConfigMap volume | Nội dung volume có thể cập nhật theo cơ chế eventual propagation. | Ứng dụng có đọc lại file? Dùng `subPath` có thể không nhận cập nhật tự động. |
| Kubernetes Secret volume | Tương tự ConfigMap volume, nhưng chứa dữ liệu nhạy cảm. | Secret được mount ra sao, ứng dụng có reload và bảo vệ nội dung không? |
| Kubernetes Secret qua env | Process nhận giá trị khi container khởi chạy. | Cần tạo container/pod mới để process nhận giá trị mới. |
| Central config service | Có thể push event hoặc client polling. | Cache, độ trễ, fallback, xác thực và hành vi khi config service lỗi. |
| Feature flag service | Thường được thiết kế để thay đổi runtime. | SDK cache, refresh interval, consistency và fallback mặc định. |
| Secret manager / vault | Có thể cấp secret động, lease hoặc version mới. | Workload có đọc version mới, renew lease và reload client không? |
| Database-backed configuration | Có thể đọc mỗi request hoặc cache trong process. | Cache invalidation, transaction và tính nhất quán giữa replica. |

### 3.1. Environment variable không tự cập nhật trong process đang chạy

Environment variable là một phần môi trường của process tại thời điểm process được tạo. Nếu thay giá trị trong manifest, deployment specification hoặc cấu hình container runtime, process hiện tại không tự nhận giá trị mới. Nền tảng thường phải tạo container/pod mới để truyền environment mới vào process.

Vì vậy, khi đổi `LOG_LEVEL`, `DATABASE_URL` hoặc `HTTP_PORT` qua environment variable, cần xem ứng dụng có cơ chế khác để cập nhật runtime hay không. Nếu không, hãy lập kế hoạch restart/recreate và kiểm tra rollout.

### 3.2. File mount và watcher

Một file cấu hình có thể được cập nhật trên filesystem nhưng ứng dụng chỉ đọc file một lần lúc startup. Khi đó, file mới không làm thay đổi hành vi cho đến khi ứng dụng reload hoặc restart.

Trên Kubernetes, ConfigMap/Secret được mount dạng volume có thể được cập nhật sau một khoảng trễ; cập nhật không phải tức thời. Mount bằng `subPath` có hành vi khác và thường không nhận nội dung cập nhật theo cách volume thông thường. Dù file đã thay đổi, ứng dụng vẫn phải có watcher hoặc cơ chế reload để nạp giá trị mới.

### 3.3. API refresh không có nghĩa mọi tham số đều được refresh

Một framework có thể cung cấp endpoint hoặc API refresh, nhưng chỉ các thành phần được tích hợp đúng mới nhận giá trị mới. Một số object được tạo từ cấu hình lúc startup có thể giữ nguyên giá trị cũ. Một số refresh có thể tạo lại component, trong khi connection đang mở vẫn dùng cấu hình trước đó.

Khi sử dụng refresh mechanism, cần xác minh danh sách tham số được hỗ trợ, phạm vi bean/component, điều kiện bảo vệ endpoint, audit log và cách kiểm tra giá trị hiệu lực. Không công khai endpoint quản trị refresh ra mạng không tin cậy.

## 4. Các loại tham số thường gặp và cách phân loại

Bảng sau là gợi ý ban đầu. Phân loại cuối cùng phải dựa trên ứng dụng, framework, thư viện và runtime đang dùng.

| Tham số | Nhóm thường gặp | Lý do / điểm cần xác minh |
|---|---|---|
| Feature flag | Runtime-dynamic | SDK thường hỗ trợ refresh/polling; cần kiểm tra cache và fallback. |
| Log level | Runtime-dynamic hoặc reload | Có thể có management API hoặc cần reload logger configuration. |
| Request timeout | Runtime-dynamic hoặc reload | Chỉ thay được nếu client/server cho phép cập nhật timeout sau khi tạo. |
| Retry count/backoff | Runtime-dynamic hoặc reload | Cần bảo đảm policy mới không tạo retry storm. |
| Rate limit threshold | Runtime-dynamic | Cần cập nhật nguyên tử và đồng bộ giữa replica/gateway. |
| Cache TTL | Runtime-dynamic hoặc reload | Cache implementation có thể hỗ trợ cập nhật TTL; entry cũ có thể giữ expiry trước đó. |
| Cache size | Reload hoặc startup-only | Phụ thuộc cách cấp phát cấu trúc và giới hạn bộ nhớ. |
| Database pool size | Runtime-dynamic hoặc reload | Pool có thể hỗ trợ resize; cần kiểm soát tổng connection đến database. |
| Database host/port | Reload hoặc startup-only | Connection factory/pool cần tạo lại; phải xử lý connection cũ. |
| Database credentials | Secret rotation + reload | Driver/pool có thể giữ connection đã xác thực bằng credential cũ. |
| HTTP listen port | Startup-only | Socket bind được tạo lúc khởi động. |
| JVM heap size | Startup-only | JVM cấp phát heap khi process khởi chạy. |
| JVM system properties | Thường startup-only | Nhiều thư viện đọc một lần khi class hoặc component khởi tạo. |
| Thread pool size | Runtime-dynamic hoặc startup-only | Phụ thuộc executor có hỗ trợ resize an toàn. |
| TLS certificate | Runtime reload hoặc restart | Proxy/server phải nạp lại key pair và TLS context. |
| Trust bundle | Runtime reload hoặc restart | Client trust manager phải đọc CA bundle mới. |
| DNS resolver/search domain | Thường startup/OS-level hoặc reload | Phụ thuộc resolver, libc, runtime và cache DNS. |
| Service account / workload identity binding | Thường cần recreate hoặc refresh token | Token và quyền có vòng đời riêng; kiểm tra cơ chế refresh của workload. |
| Volume mount / security context | Startup-only | Là cấu hình của container/pod sandbox. |
| Application profile/module | Thường startup-only | Quyết định thành phần nào được nạp khi khởi động. |

Không gắn nhãn “dynamic” chỉ vì một tham số có thể thay đổi trong giao diện quản trị. Phải xác minh API có thay đổi component đang phục vụ hay chỉ lưu giá trị cho lần khởi động tiếp theo.

## 5. Xây dựng configuration inventory

Configuration inventory là danh sách tham số có ý nghĩa vận hành, giúp đội phát triển và vận hành biết giá trị đến từ đâu, ai sở hữu, cách cập nhật và cách xác minh. Không nhất thiết ghi mọi giá trị mặc định của thư viện; hãy ưu tiên tham số ảnh hưởng đến availability, latency, security, capacity, recovery và khả năng điều tra.

Mỗi bản ghi nên có:

- **Key/name:** tên tham số ổn định, không chứa secret value.
- **Purpose:** hành vi hoặc thành phần bị ảnh hưởng.
- **Source:** environment, config file, ConfigMap, secret manager, feature flag service hoặc command-line argument.
- **Scope:** toàn dịch vụ, môi trường, region, tenant, replica hoặc component.
- **Owner:** người/nhóm chịu trách nhiệm nội dung và thay đổi.
- **Sensitivity:** public, internal, confidential hoặc secret theo phân loại của tổ chức.
- **Apply mode:** runtime-dynamic, reload-required, startup-only hoặc migration-required.
- **Refresh mechanism:** watcher, polling, push event, API, reload signal hoặc restart.
- **Validation:** miền giá trị hợp lệ, schema, ràng buộc và giá trị mặc định.
- **Dependencies:** component, connection pool, endpoint hoặc service phụ thuộc.
- **Risk / impact:** ảnh hưởng nếu sai, thiếu hoặc cập nhật không đồng bộ.
- **Verification:** nơi đọc giá trị hiệu lực và phép thử xác nhận hành vi.
- **Rollback:** giá trị hoặc phiên bản có thể khôi phục, điều kiện và owner.

### 5.1. Mẫu configuration inventory

| Key | Source | Apply mode | Owner | Validation / evidence |
|---|---|---|---|---|
| `checkout.feature.new-flow` | Feature flag service | Runtime-dynamic | Product/Checkout | SDK refresh status, effective flag per replica, synthetic journey. |
| `checkout.log.level` | Config service | Runtime-dynamic | Operations | Allowed enum, management audit, log sample after change. |
| `payment.client.timeout` | Config file | Reload-required | Payments | Positive duration range, client config version, request trace. |
| `database.url` | Secret/config manager | Reload/restart | Data platform | Endpoint allowlist, pool recreation test, connection health. |
| `server.port` | Environment | Startup-only | Service owner | Deployment diff, new pod args/env, readiness and endpoint check. |
| `jvm.maxHeap` | Container/JVM options | Startup-only | Runtime platform | Pod template, JVM startup log/metrics, memory headroom. |
| `payment.client.secret` | Secret manager | Rotation + reload | Security/Payments | Secret version, successful auth with new credential, old credential retired. |

### 5.2. Mẫu YAML metadata

```yaml
configuration:
  key: payment.client.timeout
  description: Timeout cho request từ checkout đến payment provider
  source:
    type: central-config
    scope: production
  apply_mode: reload_required
  refresh:
    mechanism: recreate_http_client
    propagation_target: all_replicas
  validation:
    type: duration
    minimum: 100ms
    maximum: 5000ms
  owner: payments-platform
  sensitivity: internal
  verification:
    signal: config_version_metric
    behavior_test: payment_timeout_test
  rollback:
    previous_version: "config-revision-41"
```

Đây là mẫu metadata minh họa. Không đưa password, token, private key hoặc secret value vào inventory. Giá trị giới hạn phải dựa trên yêu cầu và kiểm thử thực tế của dịch vụ.

## 6. Thứ tự ưu tiên và nguồn cấu hình hiệu lực

Một ứng dụng có thể nhận cùng một tham số từ nhiều nguồn: default trong code, file, environment, command-line argument, config service hoặc secret manager. Nếu không có quy tắc ưu tiên rõ ràng, nhóm có thể sửa một nguồn nhưng runtime vẫn nhận giá trị từ nguồn khác.

Ví dụ một thứ tự ưu tiên có thể là:

```text
Application defaults
        ↓ overridden by
Packaged configuration file
        ↓ overridden by
Environment-specific configuration
        ↓ overridden by
Environment variables / command-line arguments
        ↓ runtime-managed dynamic values (nếu được thiết kế)
```

Thứ tự thực tế phụ thuộc framework và ứng dụng; không được mặc định sơ đồ trên là chuẩn chung. Configuration inventory cần ghi nguồn có thẩm quyền cho từng key và cách giải quyết khi nhiều nguồn cùng định nghĩa.

Các câu hỏi cần trả lời:

- Nguồn nào là source of truth?
- Giá trị default có thể bị override ở đâu?
- Environment variable có ưu tiên hơn file không?
- Runtime dynamic value có được lưu lại hay mất sau restart?
- Nếu config service không truy cập được, ứng dụng dùng cache, default hay fail closed?
- Có thể biết runtime đang dùng revision/version nào không?
- Ai được phép thay đổi từng nguồn và thay đổi có audit trail không?

Một tham số dynamic có thể được lưu ở config service nhưng cache trong process chưa được refresh. Khi đó nguồn đã đổi nhưng runtime vẫn dùng revision cũ. Nên có config version hoặc revision metric/log để xác nhận trạng thái từng replica.

## 7. Thiết kế cập nhật runtime an toàn

Một cơ chế dynamic configuration cần có hợp đồng rõ ràng: định dạng, validation, propagation, apply, acknowledgement, rollback và observability.

### 7.1. Validate trước khi áp dụng

Không áp dụng giá trị mới nếu thiếu, sai kiểu, vượt giới hạn hoặc vi phạm quan hệ giữa các tham số. Ví dụ `retry.maxAttempts` tăng lên 100 có thể tạo tải khuếch đại; `connectionPool.maxSize` tăng quá cao có thể vượt giới hạn database; `cache.maxEntries` tăng quá lớn có thể gây memory pressure.

Validation nên gồm:

- Kiểu dữ liệu và schema.
- Min/max, enum và định dạng.
- Quan hệ giữa các giá trị, ví dụ timeout tổng phải lớn hơn timeout từng bước.
- Tính tương thích với phiên bản ứng dụng và dependency.
- Kiểm tra policy bảo mật và sensitivity.
- Quy tắc mặc định khi key không tồn tại hoặc không đọc được.

Nếu validation thất bại, giữ cấu hình hiệu lực trước đó và phát cảnh báo. Tránh nạp một phần cấu hình khiến các tham số liên quan ở trạng thái không nhất quán.

### 7.2. Cập nhật nguyên tử

Nếu một nhóm tham số phải thay đổi cùng nhau, hãy phân phối như một revision/version thống nhất. Ứng dụng nên validate toàn bộ revision trước, sau đó chuyển từ snapshot cũ sang snapshot mới bằng thao tác nguyên tử hoặc cơ chế tương đương. Điều này tránh trường hợp một replica dùng timeout mới nhưng retry policy cũ ngoài ý muốn.

### 7.3. Propagation và acknowledgement

Với nhiều replica, cần biết mỗi replica đã nhận và áp dụng revision nào. Có thể theo dõi bằng metric, log có revision ID, trạng thái config agent hoặc health/diagnostic endpoint được bảo vệ. Không nên coi event đã publish là bằng chứng mọi process đã áp dụng.

Định nghĩa timeout cho propagation. Nếu một replica không nhận được cập nhật, cần quyết định có rollback toàn bộ, loại replica khỏi traffic, retry phân phối hay chuyển thành finding. Hành vi phải phù hợp với mức độ quan trọng của tham số.

### 7.4. Kiểm soát thay đổi theo phạm vi

Ưu tiên thử trên một môi trường hoặc một nhóm replica nhỏ trước khi mở rộng. Với feature flag, có thể tăng tỷ lệ người dùng theo bước. Với timeout hoặc retry, thử trên canary và theo dõi latency, error rate, traffic đến dependency. Với startup-only, rolling restart cần kiểm tra capacity, readiness và disruption budget.

### 7.5. Rollback

Mỗi thay đổi cần biết cách trở về revision trước. Rollback phải bao gồm cả nguồn cấu hình và runtime application: nếu chỉ revert Git nhưng config service vẫn giữ giá trị mới, hệ thống chưa thực sự rollback. Với secret rotation, cần xác định thời gian hai credential cùng hợp lệ và cách thu hồi credential cũ sau khi xác minh.

## 8. Thay đổi tham số cần restart an toàn

Khi tham số là startup-only, quy trình thay đổi cần được xem như một lần rollout ứng dụng hoặc workload.

### 8.1. Trước khi restart

- Xác nhận tham số thực sự startup-only và xác định process/replica bị ảnh hưởng.
- Kiểm tra cấu hình mới đã được validate và có version rõ ràng.
- Đánh giá capacity còn lại khi lần lượt dừng hoặc thay replica.
- Kiểm tra readiness/liveness/startup probe và thời gian warm-up.
- Kiểm tra disruption budget, autoscaler và giới hạn quota.
- Xác nhận connection draining, in-flight request và shutdown hook.
- Xác định rollback version, thời gian và người chịu trách nhiệm.

### 8.2. Trong khi restart

- Triển khai theo batch/canary hoặc rolling strategy đã duyệt.
- Theo dõi số replica ready, lỗi khởi động, restart count và thời gian startup.
- Xác minh pod mới nhận đúng env/argument/config revision.
- Kiểm tra traffic đã chuyển sang replica mới và replica cũ được drain.
- Theo dõi SLI/SLO, error rate, latency, saturation và dependency connection.
- Dừng rollout nếu xuất hiện điều kiện abort đã định nghĩa.

### 8.3. Sau restart

- Xác nhận mọi replica liên quan chạy phiên bản và cấu hình mong muốn.
- Kiểm tra endpoint/port, kết nối dependency và secret access.
- Đọc log startup hoặc diagnostic signal để xác nhận giá trị đã nạp.
- Thực hiện smoke test hoặc synthetic journey.
- Cập nhật inventory, change record và evidence register.
- Đóng thay đổi sau khi đạt thời gian quan sát và điều kiện xác minh.

Không nên restart toàn bộ replica cùng lúc nếu dịch vụ cần duy trì availability và không có phương án capacity dự phòng. Với singleton hoặc stateful service, cần kế hoạch maintenance, failover hoặc rolling strategy riêng.

## 9. Secret và credential có vòng đời riêng

Secret là dữ liệu nhạy cảm như password, API key, database credential, signing key, certificate private key hoặc token. Secret thường được quản lý trong secret manager/vault hoặc hệ thống bảo mật của nền tảng. Việc phân loại runtime/restart vẫn áp dụng nhưng cần xét thêm cơ chế rotation và thời hạn credential.

| Loại secret | Cách cập nhật có thể gặp | Điều cần kiểm tra |
|---|---|---|
| API token | Secret manager cập nhật version; ứng dụng đọc lại hoặc cần refresh. | Token mới được dùng; token cũ được thu hồi đúng thời điểm. |
| Database password | Pool/client có thể cần reconnect hoặc recreate. | Connection cũ còn sống không, connection mới xác thực bằng credential mới không. |
| TLS certificate/key | Proxy/server có thể reload hoặc cần restart. | Certificate mới được trình bày, key pair khớp và client vẫn trust. |
| OAuth client secret | Client registration/cache có thể cần refresh. | Token mới được lấy thành công và token cache cũ hết hạn an toàn. |
| Cloud workload credential | Token có thể tự refresh theo identity provider. | Workload identity binding và token refresh hoạt động sau thay đổi policy. |

Không ghi secret value vào log, inventory, ticket hoặc evidence package. Chỉ lưu secret reference, version, owner, thời điểm rotation và kết quả xác minh đã che dữ liệu nhạy cảm.

### 9.1. Rotation có overlap

Nếu dependency hỗ trợ hai credential đồng thời, có thể tạo credential mới, cập nhật workload, xác minh kết nối bằng credential mới rồi mới thu hồi credential cũ. Cách này giảm nguy cơ gián đoạn. Tuy nhiên, overlap phải có giới hạn thời gian và owner; không để credential cũ tồn tại vô thời hạn.

Nếu chỉ cho phép một credential, cần maintenance/coordination plan hoặc cơ chế chuyển đổi được nhà cung cấp hỗ trợ. Phải biết các connection pool và process đang giữ credential cũ sẽ được xử lý như thế nào.

### 9.2. Không nhầm secret distribution với secret adoption

Secret manager báo version mới không chứng minh workload đã dùng version mới. Volume mount cập nhật không chứng minh ứng dụng đọc lại file. Một process có thể giữ credential trong memory hoặc connection pool. Cần xác minh từ hành vi thật: tạo kết nối mới, gọi API, bắt tay TLS hoặc đọc resource bằng credential mới.

## 10. Ví dụ thực tế: dịch vụ Checkout

Giả sử Checkout Service có các tham số:

| Key | Giá trị thay đổi | Phân loại | Cách áp dụng và kiểm tra |
|---|---|---|---|
| `checkout.feature.new-flow` | Bật/tắt luồng checkout mới | Runtime-dynamic | Feature flag SDK refresh; kiểm tra revision và tỷ lệ request đi vào luồng mới. |
| `checkout.log.level` | INFO/DEBUG | Runtime-dynamic hoặc reload | Gọi management API/reload; xác minh log mới và thời hạn bật DEBUG. |
| `payment.timeout` | 800 ms lên 1.000 ms | Reload-required nếu HTTP client cần tạo lại | Tạo client mới hoặc refresh component; theo dõi latency và timeout. |
| `payment.retry.max-attempts` | 2 lên 3 | Runtime-dynamic nếu policy hỗ trợ | Validate giới hạn; theo dõi retry rate và tải Payment Service. |
| `database.url` | Chuyển endpoint database | Reload/restart | Tạo lại pool, xác minh connection và transaction; có kế hoạch failback. |
| `database.password` | Credential mới | Secret rotation + reconnect/reload | Cập nhật secret, tạo connection mới, xác minh auth rồi thu hồi credential cũ. |
| `server.port` | 8080 lên 8081 | Startup-only | Cập nhật pod template, rolling restart, kiểm tra Service/Ingress và probe. |
| `JAVA_TOOL_OPTIONS` | Tăng `-Xmx` | Startup-only | Cập nhật deployment, restart theo batch, xác minh JVM memory và container limit. |

### 10.1. Một thay đổi dynamic

Product owner muốn bật `checkout.feature.new-flow` cho 5% traffic. Nhóm cần xác minh flag được phân phối đến đúng môi trường, SDK đang hoạt động, mỗi replica đã nhận revision và metric cho biết tỷ lệ request thực sự đi vào luồng mới. Nếu error rate hoặc latency vượt guardrail, flag phải có thể tắt nhanh. Không cần restart nếu SDK được thiết kế để refresh runtime và phép thử chứng minh hành vi đó.

### 10.2. Một thay đổi cần reload

Nhóm tăng `payment.timeout`. Nếu HTTP client được tạo một lần khi ứng dụng khởi động, thay config source chưa chắc thay timeout của client hiện tại. Cần gọi cơ chế recreate client/reload được hỗ trợ hoặc restart theo kế hoạch. Sau đó, xác minh client version/timeout hiệu lực và kiểm tra latency, timeout rate, retry rate để tránh tạo tác động dây chuyền.

### 10.3. Một thay đổi cần restart

Nhóm đổi `server.port`. Process đang chạy đã bind socket cũ; sửa environment variable của Deployment không đổi socket trong process hiện tại. Cần rollout pod mới, cập nhật Service/Ingress nếu cần, kiểm tra probe và bảo đảm traffic chỉ chuyển đến pod mới khi listener sẵn sàng.

## 11. Kiểm tra cấu hình hiệu lực và observability

Để xác nhận thay đổi, cần quan sát cả trạng thái cấu hình và kết quả hành vi. Không nên log toàn bộ cấu hình vì có thể làm lộ secret hoặc dữ liệu nhạy cảm.

Các tín hiệu hữu ích:

- Config revision/version hiện đang được áp dụng trên mỗi replica.
- Thời điểm cập nhật gần nhất và trạng thái refresh.
- Số replica đã nhận revision mới/tổng số replica.
- Số lần validation hoặc reload thất bại.
- Thời gian propagation từ nguồn đến runtime.
- Số request hoặc phiên sử dụng từng feature flag/policy.
- Hành vi sau thay đổi: latency, error rate, retry rate, saturation, connection failures.
- Secret/certificate version đang được sử dụng, không hiển thị secret value.

Diagnostic endpoint nếu có phải được bảo vệ bằng authentication/authorization và chỉ hiển thị metadata cần thiết. Tránh cung cấp API trả về mọi giá trị cấu hình hoặc secret cho người dùng không có quyền.

### 11.1. Xác minh trên nhiều replica

Với dịch vụ phân tán, kiểm tra một pod không đủ. Hãy xác minh tất cả replica hoặc một cách lấy mẫu có cơ sở, bao gồm replica mới được scale, zone khác và canary. Nếu revision không đồng nhất, cần biết đó là trạng thái rollout có chủ đích hay lỗi propagation.

### 11.2. Theo dõi tác động sau thay đổi

Một giá trị mới có thể được nạp thành công nhưng làm hệ thống hoạt động tệ hơn. Ví dụ, tăng retry có thể làm tăng tải dependency; tăng cache TTL có thể làm dữ liệu cũ lâu hơn; bật DEBUG có thể tăng I/O và lộ thông tin nhạy cảm. Đặt guardrail và khoảng quan sát phù hợp trước khi đóng change.

## 12. Quy trình thay đổi cấu hình trước production

### Bước 1: Xác định key và owner

Tra configuration inventory để biết mục đích, nguồn, scope, sensitivity, owner và apply mode. Nếu key chưa được phân loại, không tự giả định nó là dynamic; cần kiểm tra code/runtime hoặc hỏi owner.

### Bước 2: Xác định giá trị hiện tại và nguồn có thẩm quyền

Ghi revision đang hiệu lực, nguồn source of truth, giá trị trước thay đổi và các override liên quan. Xác minh không có nguồn ưu tiên cao hơn làm thay đổi kết quả.

### Bước 3: Kiểm tra giá trị mới

Validate schema, miền giá trị, quan hệ giữa tham số, compatibility và policy. Với secret, xác minh version và quyền truy cập mà không đọc hoặc đưa secret value vào log.

### Bước 4: Chọn apply mode và rollout strategy

Chọn hot reload, refresh, rolling restart hoặc maintenance/migration. Xác định replica/batch, capacity, readiness, draining, disruption budget và thời gian quan sát.

### Bước 5: Xác định guardrail và rollback

Nêu rõ điều kiện dừng, metric cần theo dõi, revision quay lui, cách khôi phục secret/certificate và người có thẩm quyền. Kiểm tra rollback có thực sự đưa runtime về giá trị trước hay chỉ thay đổi source.

### Bước 6: Thực hiện theo phạm vi nhỏ

Thử trên non-production hoặc canary phù hợp. Với dynamic config, theo dõi propagation và acknowledgement. Với restart-required, rollout theo batch và chờ readiness trước khi tiếp tục.

### Bước 7: Xác minh giá trị hiệu lực

Kiểm tra config revision/version trên các replica, trạng thái reload, log startup hoặc diagnostic signal. Sau đó chạy smoke test/synthetic journey và xem SLI, error rate, latency, saturation cùng dependency health.

### Bước 8: Mở rộng, ghi nhận và bàn giao

Chỉ mở rộng khi canary đạt guardrail. Ghi change record, evidence, người thực hiện, thời gian, kết quả, giới hạn và revision cuối. Cập nhật runbook/inventory nếu apply mode hoặc quy trình thay đổi.

## 13. Runbook khi cấu hình không được áp dụng

Khi thay đổi không có hiệu lực hoặc các replica khác nhau, điều tra theo chuỗi sau:

1. Xác nhận thay đổi đã được lưu vào đúng nguồn và đúng environment/scope.
2. Kiểm tra precedence: có environment variable, argument hoặc override khác đang thắng không?
3. Kiểm tra config agent/volume/secret đã phân phối version mới chưa.
4. Kiểm tra process có watcher/polling/refresh mechanism không.
5. Kiểm tra validation error, schema mismatch, permission hoặc network access đến config service.
6. Kiểm tra refresh có áp dụng đúng component và có báo acknowledgement không.
7. Nếu startup-only, xác nhận pod template/process mới đã được tạo và readiness thành công.
8. Kiểm tra runtime revision và hành vi thực tế, không chỉ đọc lại file nguồn.
9. Nếu propagation không nhất quán hoặc hành vi vượt guardrail, dừng rollout và rollback theo kế hoạch.

| Triệu chứng | Nguyên nhân có thể | Bằng chứng cần kiểm tra |
|---|---|---|
| File đã đổi nhưng hành vi không đổi | Ứng dụng chỉ đọc lúc startup hoặc không có watcher. | Apply mode, process start time, reload log và runtime value. |
| Một số replica dùng giá trị cũ | Event/polling lỗi, cache hoặc rollout chưa hoàn tất. | Config revision từng replica, agent status, network/error logs. |
| Giá trị mới bị ghi đè | Nguồn có precedence cao hơn. | Effective config source, env, command-line args và override. |
| Refresh báo thành công nhưng connection vẫn dùng endpoint cũ | Client/pool giữ connection hoặc object cũ. | Connection pool state, active connection metadata và request trace. |
| Pod mới không khởi động | Cấu hình sai, secret thiếu, schema mismatch hoặc quyền không đủ. | Startup logs đã che secret, events, validation result và IAM. |
| Sau thay đổi latency/error tăng | Giá trị không phù hợp hoặc tạo tải phụ thuộc. | SLI, retry rate, saturation, dependency metrics và change timeline. |
| Secret đã đổi nhưng auth thất bại | Workload chưa đọc version mới hoặc credential cũ bị thu hồi quá sớm. | Secret version metadata, connection refresh và provider audit. |

Runbook không nên yêu cầu người trực in toàn bộ environment hoặc dump cấu hình có secret. Dùng key name, revision, metadata và log đã che dữ liệu nhạy cảm.

## 14. Điều kiện nghiệm thu cho cấu hình và tham số runtime

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| CFG-INV-01 | Tham số quan trọng có owner, source, scope, sensitivity, apply mode và rollback rõ ràng. | Configuration inventory được review. |
| CFG-MODE-02 | Mỗi key được phân loại theo hành vi thực tế của ứng dụng: dynamic, reload hoặc startup-only. | Tài liệu thiết kế, kiểm thử thay đổi hoặc bằng chứng runtime. |
| CFG-PROP-03 | Dynamic/reload config được phân phối đến toàn bộ replica trong thời gian mục tiêu. | Config revision/acknowledgement theo replica và propagation metrics. |
| CFG-VALID-04 | Giá trị sai hoặc ngoài miền bị từ chối, giữ cấu hình hiệu lực an toàn và phát cảnh báo. | Validation test và log/alert đã che dữ liệu nhạy cảm. |
| CFG-RESTART-05 | Startup-only config được áp dụng qua rollout/restart có readiness, capacity và rollback. | Deployment record, pod startup evidence và smoke test. |
| CFG-SECRET-06 | Secret rotation được xác minh bằng hành vi sử dụng version mới; secret value không lộ trong log/evidence. | Secret version metadata, successful auth test và audit record. |
| CFG-OBS-07 | Có cách quan sát revision hiệu lực và tác động hành vi sau thay đổi. | Dashboard, diagnostic metadata và SLI. |
| CFG-ROLLBACK-08 | Có thể khôi phục revision trước và xác minh runtime thực sự quay về. | Rollback exercise hoặc change record đã thử. |
| CFG-ACCESS-09 | Chỉ principal được phép mới thay đổi cấu hình nhạy cảm hoặc gọi refresh endpoint. | IAM/policy review, access test và audit trail. |

Tiêu chí phải áp dụng cho đúng môi trường và phiên bản. Một phép thử ở staging có thể chứng minh cơ chế, nhưng nếu production dùng config service, trust store hoặc policy khác thì cần bằng chứng tương ứng cho production.

## 15. Những lỗi thường gặp

**Cho rằng sửa ConfigMap là ứng dụng đã đổi cấu hình.** ConfigMap có thể đã cập nhật nhưng process không đọc lại file hoặc environment. Hãy kiểm tra delivery, load và effective behavior.

**Cho rằng mọi tham số trong file đều reload được.** Ứng dụng có thể chỉ đọc file lúc startup. Cần xác minh watcher hoặc reload API thực sự tồn tại.

**Dùng refresh endpoint mà không biết phạm vi.** Một số component không được refresh, một số object cần tạo lại và một số connection cũ tiếp tục hoạt động. Hãy kiểm thử từng key quan trọng.

**Không kiểm tra precedence.** Sửa file nhưng env/argument override vẫn thắng. Cần xác định source of truth và effective source.

**Chỉ kiểm tra một replica.** Replica khác có thể chưa nhận event hoặc đang chạy revision cũ. Cần theo dõi toàn bộ target hoặc chiến lược lấy mẫu có kiểm soát.

**Restart tất cả replica cùng lúc.** Dịch vụ có thể mất capacity hoặc gián đoạn. Hãy dùng rollout strategy phù hợp và chờ readiness.

**Tăng timeout/retry mà không xem tác động phụ thuộc.** Thay đổi có thể làm tăng thời gian giữ connection và khuếch đại tải. Cần guardrail theo SLI và dependency metrics.

**Cập nhật secret nhưng không làm mới connection.** Process hoặc pool có thể giữ credential cũ. Cần xác minh kết nối mới dùng secret version mới trước khi thu hồi credential cũ.

**Log toàn bộ cấu hình để debug.** Cách này có thể làm lộ password, token hoặc private key. Chỉ log key/revision/trạng thái và che dữ liệu nhạy cảm.

**Không có rollback.** Nếu giá trị mới gây lỗi, nhóm không biết quay lại nguồn nào hoặc runtime nào vẫn dùng revision mới. Mỗi thay đổi cần rollback plan và cách xác minh.

## 16. Checklist thực hành trước ORR

- [ ] Các tham số quan trọng có trong configuration inventory và có owner.
- [ ] Mỗi key có source of truth, scope, sensitivity và quy tắc precedence.
- [ ] Apply mode được xác minh bằng hành vi thực tế, không chỉ dựa trên định dạng file.
- [ ] Runtime-dynamic có cơ chế propagation, validation, acknowledgement và rollback.
- [ ] Reload-required có phạm vi reload, tác động và cách xác minh component đã nạp giá trị mới.
- [ ] Startup-only có rolling restart/recreate plan, capacity, readiness và rollback.
- [ ] ConfigMap/Secret/env/file mount được kiểm tra theo đúng cách process tiêu thụ.
- [ ] Có config revision/version để xác định trạng thái trên từng replica.
- [ ] Giá trị mới được validate và giá trị sai bị từ chối an toàn.
- [ ] Secret rotation có overlap/reconnect/reload plan và không làm lộ secret value.
- [ ] Diagnostic/refresh endpoint được bảo vệ bằng quyền phù hợp.
- [ ] Có dashboard/alert theo dõi propagation, reload failure và tác động lên SLI.
- [ ] Runbook xử lý cấu hình không áp dụng được đã được review hoặc diễn tập.
- [ ] Rollback đã được kiểm tra và xác nhận runtime thực sự quay về revision trước.
- [ ] Evidence có môi trường, phiên bản, thời điểm, owner, revision và giới hạn rõ ràng.

Một dịch vụ sẵn sàng về cấu hình khi nhóm biết mỗi tham số được tiêu thụ ở thời điểm nào, có thể thay đổi theo cơ chế nào và cách xác minh giá trị đã có hiệu lực. Khi thay đổi có thể ảnh hưởng đến availability, security hoặc capacity, cần thực hiện theo quy trình kiểm soát, quan sát kết quả và lưu bằng chứng. Cách làm này giúp người trực xử lý thay đổi có chủ đích và tránh nhầm lẫn giữa cấu hình đã lưu với hành vi thực tế của dịch vụ.
