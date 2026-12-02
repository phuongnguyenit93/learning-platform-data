# Thiết lập cảnh báo và hướng dẫn xử lý cho từng khả năng nền tảng

> **Chương:** Quan sát và hiệu năng. **Học phần:** DEVOPS_BACKSTAGE — xây dựng cổng thông tin lập trình viên với Backstage, kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; phát triển plugin, tích hợp công cụ DevOps, quản lý danh tính và triển khai portal an toàn. Bài học hướng dẫn thiết kế cảnh báo có thể hành động và runbook cho từng khả năng của developer portal, từ Software Catalog, Scaffolder và TechDocs đến plugin, tích hợp SCM/CI/CD, identity và chính Backstage backend/frontend.

## 1. Mục tiêu và nguyên tắc vận hành

Developer portal là một nền tảng gồm nhiều khả năng phụ thuộc lẫn nhau. Portal có thể vẫn mở được nhưng Catalog không cập nhật, template không tạo repository, TechDocs không build, plugin không gọi được API hoặc đăng nhập bị lỗi. Một cảnh báo chỉ dựa trên trạng thái process sẽ bỏ sót các sự cố này.

Mục tiêu của observability là phát hiện sớm tác động tới công việc của developer, xác định đúng thành phần gây lỗi và cung cấp bước xử lý an toàn. Mỗi cảnh báo cần trả lời được:

- Khả năng nào đang bị ảnh hưởng?
- Người dùng hoặc workflow nào không hoàn thành được?
- Mức độ ảnh hưởng và phạm vi ra sao?
- Tín hiệu nào chứng minh sự cố?
- Ai là owner và ai cần được thông báo?
- Hành động đầu tiên để giảm tác động là gì?
- Cách xác minh phục hồi và điều kiện đóng incident là gì?

Sau bài học, người học có thể:

1. Xây dựng service map cho Backstage portal và các dependency.
2. Chọn SLI/SLO theo trải nghiệm người dùng và khả năng nền tảng.
3. Thiết kế cảnh báo cho Catalog, Scaffolder, TechDocs, plugin, SCM/CI/CD integration, identity và portal runtime.
4. Viết rule dựa trên error rate, latency, saturation, freshness và workflow outcome.
5. Thiết lập severity, ownership, routing, deduplication và escalation.
6. Viết runbook có trigger, triage, mitigation, recovery và verification.
7. Kiểm thử alert bằng synthetic probe và failure drill trong môi trường lab.
8. Giảm alert fatigue, bảo vệ dữ liệu telemetry và cải thiện runbook từ incident thực tế.

**Nguyên tắc:** cảnh báo theo tác động và triệu chứng có thể hành động; dashboard dùng để điều tra; runbook dẫn tới hành động và xác minh. Không tạo cảnh báo chỉ vì một metric thay đổi nếu không có ý nghĩa vận hành.

## 2. Bản đồ khả năng và dependency

Trước khi viết alert, lập bản đồ những phần mà developer portal cung cấp và các hệ thống phụ thuộc.

| Khả năng | Thành phần Backstage thường liên quan | Dependency bên ngoài | Tác động khi lỗi |
|---|---|---|---|
| Portal UI | Frontend, backend proxy, routing | Browser, ingress, DNS, TLS | Người dùng không truy cập hoặc thao tác được |
| Software Catalog | Catalog backend, providers, processors | SCM, database, identity source | Service/owner/relations stale hoặc không tìm thấy |
| Software Templates | Scaffolder backend, task workers, actions | SCM, CI/CD, cloud, secret manager | Không tạo được service hoặc resource |
| TechDocs | TechDocs backend, generator/publisher | SCM, object storage, search | Tài liệu không build hoặc không hiển thị |
| Search | Search backend, collators, index | Catalog, TechDocs, search engine | Không tìm thấy service/tài liệu |
| Plugin | Frontend extension, backend plugin | Plugin API, internal services | Một chức năng cụ thể lỗi |
| SCM integration | Integration config/provider | GitHub/GitLab/Bitbucket | Discovery, fetch hoặc scaffolding lỗi |
| CI/CD integration | Plugin/backend proxy | CI system, webhook/API | Trạng thái pipeline không cập nhật |
| Identity/permissions | Auth providers, permission framework | IdP, group/role source | Login hoặc quyền truy cập sai |
| Runtime | Node.js process, database pool, cache | Kubernetes/VM, network, database | Portal chậm, crash hoặc mất khả năng phục vụ |

Một khả năng có thể phụ thuộc nhiều service. Ví dụ Catalog discovery cần credential SCM, provider scheduler, GitHub API, Catalog processing và database. Alert “Catalog sync failed” nên giúp xác định bước nào lỗi thay vì chỉ thông báo chung chung.

### 2.1. Vẽ critical path

Ví dụ hành trình tạo service:

~~~mermaid
flowchart LR
    A["Developer UI"] --> B["Scaffolder API"]
    B --> C["Task worker"]
    C --> D["SCM integration"]
    C --> E["CI/CD action"]
    C --> F["Secret / cloud API"]
    D --> G["New repository"]
    G --> H["Catalog descriptor"]
    H --> I["Catalog provider / processor"]
    I --> J["Software Catalog"]
    J --> K["Portal entity page"]
    K --> L["TechDocs"]
~~~

Khi workflow lỗi, runbook phải chỉ ra critical path và điểm cần kiểm tra. Không quy mọi lỗi về frontend nếu request đã tới backend và thất bại ở SCM API.

### 2.2. Xác định service owner

Mỗi capability cần có owner kỹ thuật và escalation path. Catalog owner có thể khác owner của identity provider hoặc GitHub integration. Dùng Catalog ownership metadata để liên kết service, nhưng phải có fallback khi chính Catalog đang lỗi.

## 3. Phân biệt metrics, logs, traces và synthetic checks

| Loại telemetry | Dùng để trả lời | Ví dụ |
|---|---|---|
| Metrics | Vấn đề xảy ra bao nhiêu, kéo dài bao lâu, mức độ lớn thế nào? | Request rate, error ratio, p95 latency, queue depth |
| Logs | Request/task cụ thể thất bại vì sao? | Provider error, task step failure, API response |
| Traces | Request đi qua những service nào và chậm ở đâu? | UI → backend → plugin proxy → SCM API |
| Synthetic checks | Một hành trình quan trọng có thực sự hoàn thành không? | Login, tìm entity, mở TechDocs, tạo template thử nghiệm |
| Events/audit | Ai thay đổi gì và khi nào? | Permission update, provider config change, template execution |

Không dùng một loại telemetry thay thế tất cả. Metrics phát hiện nhanh; logs/traces hỗ trợ chẩn đoán; synthetic checks chứng minh journey; audit cho biết thay đổi vận hành.

### 3.1. Correlation identifiers

Dùng request ID, trace ID, task ID, entity ref và release/config revision để nối các tín hiệu. Những identifier chi tiết phù hợp với log/trace; không đưa user ID, token hoặc request ID có cardinality cao vào metric labels.

## 4. Xây dựng SLI và SLO cho portal

SLI là phép đo chất lượng dịch vụ; SLO là mục tiêu cần đạt trong một khoảng thời gian. Chọn SLI phản ánh điều người dùng cần hoàn thành.

| SLI | Cách đo | Ví dụ SLO minh họa |
|---|---|---|
| Portal availability | Request hợp lệ tới UI/API nhận phản hồi thành công | 99,9% trong 30 ngày |
| API latency | p95/p99 theo route quan trọng | p95 dưới 500 ms cho route nội bộ đã xác định |
| Catalog freshness | Tuổi của dữ liệu source-to-entity | 95% entity critical cập nhật trong 60 phút |
| Catalog query success | Tỷ lệ truy vấn entity thành công | 99,5% |
| Scaffolder success | Tỷ lệ task hoàn thành hợp lệ | 98% task đủ điều kiện |
| TechDocs availability | Tỷ lệ trang docs được tải thành công | 99,5% |
| Search success | Tỷ lệ truy vấn trả kết quả phù hợp theo tiêu chí | Theo baseline và relevance review |
| Login success | Tỷ lệ login hợp lệ thành công | Theo SLO identity của tổ chức |

Các con số chỉ là ví dụ khởi đầu. Chọn mục tiêu dựa trên baseline, criticality, giờ hỗ trợ, dependency và cam kết nội bộ. Không coi một ngưỡng mẫu là SLO mặc định của Backstage.

### 4.1. Chọn denominator chính xác

Ví dụ availability không nên tính cả request bị client hủy trước khi tới backend nếu không phản ánh lỗi server. Scaffolder success không nên coi task bị user chủ động hủy là lỗi nền tảng. Catalog freshness cần xác định entity nào thuộc scope và timestamp nào đại diện cho source update/processing completion.

### 4.2. SLO theo khả năng

Portal có thể đạt availability tổng thể nhưng một plugin quan trọng không đạt SLO. Thiết lập SLO cho các capability quan trọng và SLI tổng hợp để có cái nhìn toàn portal. Không tạo quá nhiều SLO nhỏ đến mức không thể duy trì.

## 5. Alert theo triệu chứng và error budget

Cảnh báo nên ưu tiên triệu chứng ảnh hưởng người dùng:

- Tỷ lệ request lỗi tăng.
- Latency vượt ngưỡng đủ lâu.
- Journey quan trọng không hoàn thành.
- Catalog freshness vượt ngưỡng.
- Scaffolder task thất bại tăng.
- TechDocs không thể publish hoặc tải.
- Login/authorization thất bại trên diện rộng.
- Dependency saturation làm mất khả năng phục vụ.

Error budget thể hiện mức lỗi còn được phép trong SLO window. Khi burn rate cao, ưu tiên khôi phục độ tin cậy và giảm thay đổi rủi ro. Alert burn rate nhanh có thể báo sự cố trước khi toàn bộ error budget bị tiêu thụ.

### 5.1. Burn rate

Burn rate = error rate thực tế / error budget error rate cho cùng SLO. Dùng nhiều cửa sổ thời gian để phát hiện cả sự cố nhanh và sự cố kéo dài. Chọn cửa sổ/threshold theo traffic và policy; tránh cảnh báo từ một spike ngắn không ảnh hưởng đáng kể.

### 5.2. Alert không đồng nghĩa incident

Một cảnh báo có thể là tín hiệu cần điều tra, nhưng incident cần đánh giá impact, severity và response owner. Alert rule nên mô tả symptom, threshold, duration và link runbook; on-call xác nhận phạm vi và mở incident theo policy.

## 6. Thiết kế severity và routing

Một hệ thống severity rõ giúp người trực biết mức độ khẩn cấp.

| Severity | Mức ảnh hưởng | Ví dụ | Phản ứng |
|---|---|---|---|
| SEV1 / Critical | Portal hoặc capability critical ngừng trên diện rộng, có rủi ro bảo mật/dữ liệu nghiêm trọng | Login toàn hệ thống hỏng, permission bypass, mất dữ liệu Catalog | Paging ngay, incident commander, ưu tiên mitigation |
| SEV2 / High | Nhiều team không hoàn thành workflow quan trọng | Scaffolder hỏng cho phần lớn service template | Paging/on-call theo policy, cập nhật stakeholder |
| SEV3 / Medium | Một capability suy giảm, có workaround | TechDocs build chậm, một provider sync trễ | Ticket/notification và xử lý trong giờ hỗ trợ |
| SEV4 / Low | Vấn đề nhỏ hoặc không ảnh hưởng trực tiếp | Một repository metadata warning | Theo dõi backlog, xử lý theo lịch |

Severity cần căn cứ blast radius, criticality, duration, workaround và risk. Một lỗi chỉ ảnh hưởng một plugin nhưng plugin đó dùng cho thao tác production-critical có thể cần severity cao hơn lỗi diện rộng nhưng không ảnh hưởng công việc.

### 6.1. Routing

- Catalog alerts → Catalog/platform catalog owner.
- Scaffolder alerts → Developer experience/platform automation owner.
- TechDocs alerts → Documentation platform owner.
- SCM/CI/CD integration alerts → Integration owner và SCM/CI owner khi dependency lỗi.
- Identity/permission alerts → Identity/security on-call.
- Runtime/database alerts → Platform infrastructure/SRE.
- Security/privacy alert → Security incident process.

Mỗi alert cần fallback route nếu owner chính không phản hồi. Không phụ thuộc duy nhất vào link Catalog owner khi Catalog đang không truy cập được; duy trì contact map/runbook ngoài portal.

### 6.2. Deduplication và grouping

Gom alert theo capability, provider, environment hoặc incident ID. Tránh một lỗi GitHub API tạo hàng trăm alert giống nhau cho từng repository. Giữ thông tin repository/entity cụ thể trong annotations/logs, còn alert group theo nguyên nhân chung.

## 7. Chuẩn hóa nội dung một alert

Mỗi alert nên có:

- Tên mô tả symptom và capability.
- Severity và environment.
- Summary ngắn, không suy đoán nguyên nhân.
- Description gồm metric/query, threshold, duration và impact.
- Owner/team và escalation route.
- Runbook URL hoặc mã runbook.
- Dashboard và log/trace query.
- Entity/service/provider identifier phù hợp.
- Điều kiện resolve/clear.
- Link incident/change nếu có.

Ví dụ annotation:

~~~yaml
labels:
  severity: warning
  capability: catalog
  team: platform-catalog
annotations:
  summary: "Catalog source freshness is above target"
  description: "Critical catalog entities have not been refreshed within the configured freshness objective."
  runbook_url: "https://runbooks.example.internal/backstage/catalog-freshness"
  dashboard_url: "https://grafana.example.internal/d/backstage-catalog"
~~~

Tên label, routing key và URL là ví dụ. Thay bằng quy ước alerting của tổ chức.

## 8. Cảnh báo Software Catalog

Catalog cần quan sát cả query path lẫn data ingestion path.

### 8.1. Các tín hiệu quan trọng

| Tín hiệu | Phát hiện |
|---|---|
| Entity query error ratio | Developer không tìm hoặc mở entity được |
| Catalog API latency | Trang entity/list chậm |
| Provider run failure | Discovery từ SCM thất bại |
| Provider schedule lag | Provider không chạy đúng lịch |
| Catalog processing error | Descriptor không parse/validate được |
| Entity freshness age | Metadata stale so với source |
| Unresolved owner references | Ownership relation không resolve |
| Location count anomaly | Nguồn catalog tăng/giảm bất thường |
| Duplicate entity refs | Nhiều source khai báo cùng identity |
| Database pool saturation | Catalog query/processing bị nghẽn |

### 8.2. Phân biệt discovery và processing

Provider discovery tìm repository/location. Catalog processing fetch descriptor, validate schema và resolve references. Hai giai đoạn có lịch và trạng thái khác nhau. Nếu repository mới không xuất hiện, điều tra provider, credential, filter, branch và path. Nếu location có nhưng entity processing error, điều tra descriptor, processor và owner/System references.

### 8.3. Runbook: Catalog freshness vượt ngưỡng

**Trigger:** entity critical không được cập nhật trong thời gian mục tiêu hoặc provider không có lần chạy thành công gần đây.

**Triage:**

1. Xác định phạm vi: một entity, một provider hay toàn Catalog.
2. Kiểm tra provider last-run, duration, schedule lag và error.
3. Kiểm tra SCM status, credential, rate limit và network.
4. Xác minh repository, branch, descriptor path và commit.
5. Kiểm tra Catalog Location và processing errors.
6. Kiểm tra owner/System entity có tồn tại.
7. Xem database pool, queue/backlog và backend health.

**Mitigation:**

- Nếu credential hết hạn, rotate theo runbook SCM và rollout backend.
- Nếu provider filter sai, sửa config qua review và deploy.
- Nếu descriptor lỗi, sửa source YAML và refresh location.
- Nếu rate limit, giảm scan scope/frequency và tôn trọng reset time.
- Nếu backlog lớn, xử lý capacity/queue theo giới hạn an toàn.

**Verification:**

- Provider run thành công.
- Repository/location được phát hiện.
- Entity processing hoàn tất.
- Metadata khớp commit source.
- Owner/System relations resolve.
- Freshness age giảm về trong mục tiêu.

Không xóa entity/location hàng loạt để ép Catalog đồng bộ.

## 9. Cảnh báo Software Templates và Scaffolder

Scaffolder là workflow nhiều bước, có thể gọi SCM, CI/CD, cloud, secret manager và custom actions. Chỉ nhìn HTTP response của Scaffolder API sẽ không đủ; cần quan sát task lifecycle và từng step.

### 9.1. Tín hiệu

- Task success/failure/cancel rate.
- Task duration p50/p95.
- Queue depth và oldest task age.
- Step failure theo action ID.
- SCM repository creation failure.
- CI/CD bootstrap failure.
- Cloud provisioning failure.
- Secret lookup/permission error.
- Retry count và duplicate resource creation.
- Task stuck hoặc không có heartbeat/progress.

Không giả định tất cả metric này có sẵn mặc định. Có thể cần instrument task events, action wrapper hoặc log-based metrics theo phiên bản Backstage.

### 9.2. Runbook: Scaffolder task failure tăng

**Trigger:** tỷ lệ task thất bại vượt baseline hoặc một action critical lỗi liên tục.

**Triage:**

1. Xác định template name/version, task ID và step/action thất bại.
2. Phân biệt user input validation với lỗi hệ thống.
3. Kiểm tra Scaffolder backend logs và task event timeline.
4. Kiểm tra SCM token/App permission và repository naming/policy.
5. Kiểm tra CI/CD API, cloud quota, secret manager và network.
6. Kiểm tra thay đổi template/action gần nhất.
7. Kiểm tra task retry có tạo resource trùng không.

**Mitigation:**

- Tạm dừng template/action bị lỗi nếu có nguy cơ tạo resource sai.
- Roll back template version hoặc action package theo release policy.
- Khôi phục credential/permission qua quy trình quản trị.
- Xử lý task dở dang bằng task ID và idempotency key.
- Thông báo workaround có kiểm soát cho developer.

**Verification:**

- Một task thử nghiệm hoàn thành từ đầu đến cuối.
- Repository/resource chỉ được tạo một lần.
- Catalog descriptor hợp lệ và owner resolve.
- Pipeline được khởi tạo và trả link đúng.
- Không có task backlog bất thường.

Không tự động retry mọi task thất bại nếu action có side effect không idempotent.

## 10. Cảnh báo TechDocs

TechDocs có thể thất bại ở bước đọc source, build docs, publish artifact, lưu object storage, indexing hoặc render trang.

### 10.1. Tín hiệu

- Docs build failure rate.
- Build duration và queue age.
- Publish/upload failure.
- Artifact missing hoặc version mismatch.
- Object storage latency/error.
- Search indexing lag.
- Docs page load error/latency.
- Repository source fetch failure.

### 10.2. Runbook: TechDocs build hoặc publish lỗi

**Triage:**

1. Xác định entity ref, repository, docs path và commit.
2. Xác định lỗi xảy ra ở fetch, generator, plugin, publish hay render.
3. Kiểm tra mkdocs.yml, dependencies và plugin version.
4. Kiểm tra builder image/toolchain.
5. Kiểm tra object storage permission/quota/network.
6. Kiểm tra artifact path và cache.
7. Kiểm tra TechDocs backend logs và build output đã redact.

**Mitigation:**

- Khôi phục dependency/plugin version tương thích.
- Sửa docs config qua pull request.
- Khôi phục storage permission hoặc quota.
- Rebuild một entity trước khi chạy hàng loạt.
- Giữ bản docs cuối cùng còn hợp lệ nếu policy cho phép.

**Verification:**

- Build hoàn tất với commit dự kiến.
- Artifact được publish và đọc được.
- Entity link mở đúng tài liệu.
- Search index cập nhật theo policy.
- Không lộ nội dung private trong public docs.

Nếu chỉ một repository lỗi build, không paging toàn platform trừ khi lỗi chỉ ra regression ở builder dùng chung.

## 11. Cảnh báo Search và discoverability

Search phụ thuộc vào collator, index backend, dữ liệu Catalog/TechDocs và query API.

Tín hiệu cần theo dõi:

- Search request error ratio và latency.
- Indexing/collation job failure.
- Index freshness hoặc lag.
- Document count bất thường.
- Search zero-result rate theo query class.
- Backend/search engine saturation.

### Runbook: Search không trả kết quả mới

1. Xác định query và loại entity/document bị thiếu.
2. Kiểm tra entity có tồn tại trong Catalog không.
3. Kiểm tra collator source và lần chạy gần nhất.
4. Kiểm tra indexer/search backend và queue.
5. Kiểm tra filter, permission và document visibility.
6. Reindex phạm vi nhỏ trước khi chạy toàn bộ.
7. Xác minh kết quả không làm lộ tài liệu private.

Zero-result không phải lúc nào cũng là lỗi. Phân biệt query không có kết quả hợp lệ với dữ liệu bị mất khỏi index.

## 12. Cảnh báo plugin và tích hợp DevOps

Plugin có thể có frontend route, backend plugin, proxy và external API. Một plugin lỗi không nhất thiết làm toàn portal ngừng hoạt động.

### 12.1. Tín hiệu

- Plugin route/API error ratio.
- External dependency latency.
- Proxy timeout và connection error.
- Webhook delivery lag/failure.
- API quota/rate limit.
- Data freshness của trạng thái build/deploy.
- Plugin-specific task/job failures.
- Frontend JavaScript error theo release/browser.

### 12.2. Runbook: Plugin không hiển thị trạng thái CI/CD

1. Xác định plugin, entity/service và CI project.
2. Kiểm tra entity annotation/project mapping.
3. Kiểm tra backend proxy route và URL config.
4. Kiểm tra credential, scope và external API status.
5. Kiểm tra webhook delivery hoặc polling schedule.
6. Kiểm tra response schema/API version.
7. Xác định lỗi có ảnh hưởng một project hay toàn integration.

Mitigation có thể là khôi phục mapping, credential hoặc API config; giảm polling; dùng link trực tiếp tới CI system trong lúc plugin phục hồi. Không giả lập trạng thái build thành công khi integration không lấy được dữ liệu.

Verification cần chứng minh plugin hiển thị đúng pipeline/build ID và timestamp mới nhất, đồng thời không truy cập vượt quyền người dùng.

## 13. Cảnh báo Identity và Permission

Identity failure có thể ảnh hưởng toàn portal và có rủi ro bảo mật. Tách login availability khỏi authorization correctness.

### 13.1. Tín hiệu

- Login success/failure rate.
- OIDC/SAML callback error.
- Token exchange/refresh failure.
- Group sync lag.
- Permission evaluation error/latency.
- Unexpected deny spike.
- Unexpected allow/policy bypass signal.
- Session/cookie validation error.

### 13.2. Runbook: Login failure tăng

1. Xác định IdP và phạm vi user/tenant/region.
2. Kiểm tra callback URL, certificate, client configuration và clock.
3. Kiểm tra IdP status, DNS/network và token endpoint.
4. Kiểm tra backend auth logs đã redact.
5. Kiểm tra thay đổi gần nhất ở auth provider/config.
6. Dùng account test được phê duyệt để xác minh.
7. Nếu cần, bật phương án đăng nhập dự phòng đã được security phê duyệt.

Không tắt authentication hoặc permission policy để khôi phục nhanh. Không ghi access token, refresh token, session cookie hoặc assertion vào log.

### 13.3. Runbook: Permission sai

Nếu người dùng bị deny bất thường, kiểm tra identity/group sync, policy condition, resource reference và plugin permission integration. Nếu phát hiện truy cập trái phép, xử lý theo security incident process, preserve audit evidence và thu hồi session/credential khi được chỉ định.

## 14. Cảnh báo portal runtime và database

Quan sát backend/frontend runtime, container/VM, database và network.

| Tín hiệu | Ý nghĩa |
|---|---|
| Process restart/OOM | Runtime mất ổn định |
| CPU throttling | Request xử lý chậm do thiếu CPU |
| Heap/GC pressure | Node.js memory pressure và latency |
| Event loop lag | Backend không xử lý callback kịp |
| DB pool wait/exhaustion | Request chờ connection |
| DB query latency/error | Catalog/task/query chậm hoặc lỗi |
| Cache hit/miss/eviction | Tăng tải lên dependency |
| Network/DNS/TLS error | Không gọi được SCM/IdP/storage |
| Disk/object storage saturation | Build/publish hoặc logging bị ảnh hưởng |

### 14.1. Runbook: API latency tăng

1. Xác định route, percentile và environment bị ảnh hưởng.
2. So sánh request rate, error rate và latency theo backend replica.
3. Mở trace để tìm span chậm.
4. Kiểm tra event loop lag, CPU, heap/GC và connection pool.
5. Kiểm tra database query, cache, SCM/IdP/external API.
6. Đối chiếu deployment/config change gần nhất.
7. Scale hoặc rollback theo evidence và capacity policy.

Không scale backend vô hạn nếu database pool là bottleneck; việc tăng replica có thể làm số connection đồng thời vượt giới hạn database.

### 14.2. Readiness và liveness

Probe phải phản ánh đúng mục đích. Liveness xác định process cần restart; readiness xác định instance có thể nhận traffic. Không đưa dependency chập chờn vào liveness nếu điều đó khiến toàn bộ Pod restart dây chuyền. Health endpoint và semantics cụ thể phụ thuộc Backstage app/deployment implementation; xác minh route thực tế trước khi cấu hình probe.

## 15. Ví dụ Prometheus alert rules

Ví dụ sau giả định hệ thống đã instrument các metric tương ứng. Tên metric/labels là minh họa, không phải cam kết rằng Backstage phát ra sẵn các metric này.

~~~yaml
groups:
  - name: backstage-portal
    rules:
      - alert: BackstageApiHighErrorRate
        expr: |
          sum(rate(backstage_http_requests_total{status=~"5.."}[5m]))
          /
          clamp_min(sum(rate(backstage_http_requests_total[5m])), 1)
          > 0.05
        for: 10m
        labels:
          severity: page
          capability: portal
          team: platform
        annotations:
          summary: "Backstage API error rate is elevated"
          runbook_url: "https://runbooks.example.internal/backstage/api-errors"

      - alert: BackstageCatalogProviderFailing
        expr: |
          increase(backstage_catalog_provider_failures_total[30m]) > 0
        for: 5m
        labels:
          severity: ticket
          capability: catalog
          team: platform-catalog
        annotations:
          summary: "Catalog provider has failed"
          runbook_url: "https://runbooks.example.internal/backstage/catalog-provider"

      - alert: BackstageScaffolderFailureRatio
        expr: |
          sum(rate(backstage_scaffolder_tasks_total{result="failed"}[15m]))
          /
          clamp_min(sum(rate(backstage_scaffolder_tasks_total[15m])), 1)
          > 0.10
        for: 10m
        labels:
          severity: page
          capability: scaffolder
          team: developer-experience
        annotations:
          summary: "Scaffolder task failure ratio is high"
          runbook_url: "https://runbooks.example.internal/backstage/scaffolder"

      - alert: BackstageTechDocsBuildFailures
        expr: |
          increase(backstage_techdocs_build_failures_total[30m]) > 3
        for: 10m
        labels:
          severity: ticket
          capability: techdocs
          team: developer-experience
        annotations:
          summary: "TechDocs build failures increased"
          runbook_url: "https://runbooks.example.internal/backstage/techdocs"
~~~

### 15.1. Kiểm tra rule trước khi bật paging

- Metric có thực sự được export không?
- Label và status code có đúng schema instrumentation không?
- Counter có reset theo process restart đúng cách không?
- Query có chia cho zero hoặc thiếu series không?
- Traffic thấp có làm ratio nhiễu không?
- Alert có fire khi không có data không?
- Rule có chạy đúng environment và scrape interval không?

Dùng promtool hoặc cơ chế validation của monitoring platform để kiểm tra syntax. Chạy thử query trên dữ liệu lab trước khi route paging production.

### 15.2. Không có data

No data khác zero. Nếu metric biến mất do exporter chết, query có thể trả rỗng và không kích hoạt alert như mong muốn. Tạo alert riêng cho target down, scrape failure hoặc telemetry pipeline failure.

## 16. Ví dụ Alertmanager routing

Cấu hình minh họa cho grouping và routing theo capability/team:

~~~yaml
route:
  receiver: platform-default
  group_by:
    - alertname
    - environment
    - capability
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - capability="catalog"
      receiver: platform-catalog
    - matchers:
        - capability="scaffolder"
      receiver: developer-experience
    - matchers:
        - capability="identity"
      receiver: identity-oncall
    - matchers:
        - severity="page"
      receiver: platform-pager

receivers:
  - name: platform-default
  - name: platform-catalog
  - name: developer-experience
  - name: identity-oncall
  - name: platform-pager
~~~

Đây là skeleton; bổ sung receiver integration, inhibition, mute timing và matcher syntax theo phiên bản Alertmanager. Kiểm tra thứ tự route và continue behavior để tránh alert bị bắt ở route trước mà không tới escalation route dự kiến.

### 16.1. Inhibition

Nếu toàn bộ Backstage backend down, có thể tạo nhiều alert con như Catalog API, Scaffolder API và TechDocs API. Dùng inhibition để giảm noise khi có alert cha đã xác nhận, nhưng không che security alert hoặc dependency issue độc lập.

## 17. Runbook chuẩn cho mọi cảnh báo

Một runbook nên có cấu trúc thống nhất để người trực không phải tự suy luận khi đang xử lý incident.

### 17.1. Header

- Tên capability và alert.
- Severity, service/environment.
- Owner chính và fallback.
- Dashboard, logs, traces và liên kết liên quan.
- Ngày cập nhật và người review.
- Preconditions/permission cần thiết.

### 17.2. Trigger và impact

Mô tả chính xác điều kiện alert, threshold, duration và người dùng bị ảnh hưởng. Phân biệt triệu chứng đã quan sát với giả thuyết nguyên nhân.

### 17.3. Triage

1. Xác nhận alert còn firing và dữ liệu telemetry có mới không.
2. Xác định blast radius theo user/team/region/capability.
3. Kiểm tra dependency và thay đổi gần nhất.
4. Thu thập request/task/entity ID và trace.
5. Chọn nhánh điều tra theo lỗi.
6. Ghi incident timeline và decision.

### 17.4. Mitigation

Nêu hành động có thể giảm impact, người được phép thực hiện, điều kiện trước khi chạy và tác động phụ. Ví dụ disable một template lỗi, giảm provider concurrency hoặc chuyển sang link trực tiếp tới CI system.

Không đặt lệnh destructive hoặc credential trong runbook công khai. Hành động có quyền cao cần approval/audit theo policy.

### 17.5. Recovery và verification

- Điều kiện dependency đã phục hồi.
- Synthetic test cần chạy.
- Metric cần trở về ngưỡng nào và trong bao lâu.
- Task/queue backlog cần xử lý ra sao.
- Data consistency cần đối soát thế nào.
- RTO: ghi thời gian từ lúc phát hiện/khởi tạo response đến khi journey quan trọng thực sự phục hồi; tách detection, triage, mitigation và verification.
- RPO: ghi mức mất dữ liệu nghiệp vụ có thể chấp nhận; với task hoặc provisioning đã tạo side effect, đối soát theo task ID/idempotency key trước khi retry.
- Khi nào alert có thể resolve.
- Ai xác nhận incident đóng.

### 17.6. Follow-up

Ghi root cause, contributing factors, detection gap, thời gian phát hiện/khôi phục, alert quality và action item có owner/deadline. Cập nhật runbook khi bước xử lý đã thay đổi.

## 18. Synthetic monitoring cho developer journey

Metrics có thể xanh trong khi journey vẫn lỗi do cấu hình hoặc permission. Synthetic checks thực hiện hành động an toàn để kiểm tra outcome.

| Journey | Synthetic check | Guardrail |
|---|---|---|
| Login | Account test đăng nhập qua auth flow | Chỉ dùng account test, không ghi token |
| Catalog search | Tìm entity test đã biết | Không tạo tải lớn hoặc truy vấn dữ liệu nhạy cảm |
| Entity detail | Mở entity và kiểm tra owner relation | Dùng fixture ổn định |
| Scaffolder | Chạy template test trong sandbox | Không tạo resource production |
| TechDocs | Mở trang docs test và kiểm tra nội dung marker | Không truy cập private docs trái quyền |
| CI/CD plugin | Đọc trạng thái pipeline test | Credential read-only |
| Permission | Kiểm tra allow/deny test cases | Không dùng account thật để thử bypass |

Synthetic account cần quyền tối thiểu, dữ liệu test riêng và cleanup. Tần suất probe phải đủ phát hiện lỗi nhưng không tạo load hoặc resource trùng.

## 19. Alert fatigue và chất lượng cảnh báo

Alert fatigue làm người trực bỏ qua tín hiệu quan trọng. Đánh giá từng alert định kỳ:

- Có từng yêu cầu hành động không?
- Có phát hiện impact người dùng hay chỉ metric dao động?
- Có duplicate với alert khác không?
- Threshold có quá nhạy hoặc quá chậm không?
- Owner và runbook còn đúng không?
- Alert có false positive hoặc missing data không?
- Có thể thay bằng dashboard/ticket thay vì paging không?

### 19.1. Chọn channel theo urgency

- Page: cần phản ứng ngay ngoài giờ.
- Chat/notification: cần nhận biết trong giờ hỗ trợ.
- Ticket: cần điều tra hoặc cải thiện theo backlog.
- Dashboard only: tín hiệu tham khảo, không cần hành động tức thời.

Không page cho mọi lần provider retry thành công hoặc từng repository thiếu descriptor nếu đó là trạng thái hợp lệ.

### 19.2. Review alert sau incident

Sau mỗi incident, hỏi:

- Alert có fire đủ sớm không?
- Alert có chỉ đúng capability không?
- Runbook có đưa tới đúng owner không?
- Có thiếu signal hoặc có quá nhiều noise?
- Mitigation có an toàn và hiệu quả không?
- Điều gì cần tự động hóa hoặc thêm synthetic check?

## 20. Bảo mật và privacy trong observability

Portal có thể xử lý metadata nội bộ, tên service, user identity và thông tin tích hợp. Telemetry phải tuân theo data classification.

- Không ghi access/refresh token, session cookie, private key hoặc password.
- Không log request body có PII/secret nếu không cần thiết.
- Redact Authorization, cookie và credential fields.
- Giới hạn access tới log/trace theo role.
- Đặt retention phù hợp mục đích điều tra.
- Pseudonymize user identifier khi phân tích journey.
- Không dùng user ID, entity ID không giới hạn hoặc request ID làm metric label nếu gây cardinality cao.
- Audit quyền truy cập dashboard và alert destinations.
- Không gửi nội dung nhạy cảm tới channel/chat bên ngoài phạm vi được phép.

Runbook phải chỉ ra cách thu thập evidence đã redact và nơi lưu incident artifact.

## 21. Capacity và performance signals

Alert không chỉ báo lỗi sau khi xảy ra; cần cảnh báo saturation trước khi portal mất khả năng phục vụ.

Theo dõi:

- CPU usage/throttling theo replica.
- Memory/heap/GC và OOM restart.
- Event loop lag.
- Database connection pool và query latency.
- Cache hit rate/eviction.
- Request concurrency và queue depth.
- SCM/IdP/API latency, quota và timeout.
- TechDocs build worker capacity.
- Scaffolder task queue age.
- Storage/network throughput.

### 21.1. Capacity runbook

1. Xác định thành phần saturated và thời điểm bắt đầu.
2. Kiểm tra traffic growth và workload mix.
3. Tìm downstream bottleneck trước khi scale frontend/backend.
4. Kiểm tra quota, pool size và concurrency limit.
5. Giảm batch/concurrency nếu job nền làm ảnh hưởng request interactive.
6. Scale theo capacity model và quan sát dependency.
7. Kiểm tra p95/p99 và workflow success sau thay đổi.

Scale một tầng có thể chuyển bottleneck sang database hoặc SCM API. Thực hiện theo từng bước và theo dõi toàn critical path.

## 22. Bài thực hành: thiết lập alert và runbook cho Backstage

### Mục tiêu

- Xây service map và chọn SLI/SLO.
- Thiết lập alert cho các capability.
- Định tuyến theo owner/severity.
- Viết runbook có thể thực thi.
- Chạy synthetic checks và failure drill.
- Đánh giá alert noise và xác minh phục hồi.

### Điều kiện lab

- Backstage sandbox có Catalog, Scaffolder và TechDocs.
- Prometheus/Grafana hoặc hệ thống metrics tương đương.
- Alertmanager hoặc alert routing platform.
- Log/trace backend nếu có.
- Repository/template/docs test.
- Account test và credential read-only.
- Runbook storage có quyền truy cập phù hợp.
- Không inject lỗi vào production hoặc dùng secret thật trong log.

### Thực hành A — Lập service map

1. Liệt kê frontend, backend, Catalog, Scaffolder, TechDocs, Search và plugin.
2. Liệt kê SCM, CI/CD, IdP, database, cache và storage dependency.
3. Xác định owner và fallback contact.
4. Đánh dấu critical journey và failure mode.
5. Ghi đường đi của request/task.

### Thực hành B — Định nghĩa SLI/SLO

1. Chọn ít nhất một SLI cho availability/latency.
2. Chọn một SLI cho Catalog freshness.
3. Chọn một SLI cho Scaffolder task success.
4. Chọn một SLI cho TechDocs build/publish.
5. Xác định denominator, window và exclusion.
6. Chọn SLO từ baseline lab và ghi rõ đây là mục tiêu thử nghiệm.

### Thực hành C — Tạo alert rules

1. Instrument hoặc xác nhận metric có sẵn.
2. Tạo alert cho API error/latency.
3. Tạo alert cho Catalog provider failure/freshness.
4. Tạo alert cho Scaffolder task failure.
5. Tạo alert cho TechDocs build failure.
6. Tạo alert riêng cho telemetry target down/no data.
7. Validate syntax và chạy query thử.

### Thực hành D — Routing và runbook

1. Gán severity và capability label.
2. Định tuyến về team owner.
3. Cấu hình grouping/deduplication.
4. Viết runbook cho từng alert.
5. Thêm dashboard/log/trace links.
6. Kiểm tra escalation và fallback owner.
7. Review quyền truy cập runbook.

### Thực hành E — Failure drill

1. Làm provider test fail bằng credential test không hợp lệ.
2. Tạo một Scaffolder task thất bại trong sandbox.
3. Làm TechDocs build test lỗi cấu hình.
4. Làm synthetic check phát hiện login/catalog test failure.
5. Xác nhận đúng alert fire và đúng owner nhận.
6. Thực hiện mitigation theo runbook.
7. Chạy lại synthetic check và xác minh alert resolve.

### Thực hành F — Review chất lượng

1. Ghi alert nào false positive hoặc không actionable.
2. Kiểm tra alert nào thiếu no-data detection.
3. Kiểm tra dashboard có phân đoạn capability/environment không.
4. Xác nhận log không chứa secret.
5. Điều chỉnh threshold/window theo dữ liệu lab.
6. Ghi action item và owner.

### Nhật ký lab

| Hạng mục | Evidence | Trạng thái |
|---|---|---|
| Service map | Component/dependency/owner map | Hoàn tất/chưa |
| SLI/SLO | Query, denominator, window, target | Hoàn tất/chưa |
| Alert rules | Rule file và validation output | Hoàn tất/chưa |
| Routing | Severity/team/grouping | Hoàn tất/chưa |
| Runbooks | Trigger, triage, mitigation, verification | Hoàn tất/chưa |
| Synthetic checks | Journey result | Hoàn tất/chưa |
| Failure drills | Alert event và incident timeline | Hoàn tất/chưa |
| Security review | Redaction, access, retention | Hoàn tất/chưa |

## 23. Deliverables và tiêu chí nghiệm thu

| Deliverable | Tiêu chí nghiệm thu |
|---|---|
| Service map | Có capability, dependency, owner và critical path |
| SLI/SLO catalog | Có định nghĩa, denominator, window, target và source |
| Alert rules | Query hợp lệ, có threshold/duration/labels/annotations |
| Alert routing | Severity, team, grouping, fallback và escalation |
| Catalog runbook | Discovery, processing, freshness và owner resolution |
| Scaffolder runbook | Task/step, side effect, retry và verification |
| TechDocs runbook | Fetch/build/publish/render và storage |
| Identity/plugin runbook | Auth/permission và external integration |
| Synthetic suite | Kiểm tra các journey quan trọng bằng test identity |
| Failure drill report | Có trigger, alert, mitigation và recovery evidence |
| Security review | Không lộ secret/PII, retention và access phù hợp |
| Improvement backlog | Có owner và deadline cho alert/runbook gaps |

### 23.1. Điều kiện không được bỏ qua

- Không page khi không có hành động rõ ràng.
- Không coi no-data là zero error.
- Không route mọi lỗi về cùng một owner.
- Không dùng metric names minh họa như metric mặc định nếu chưa instrument.
- Không log token, cookie hoặc private key.
- Không tự động retry action có side effect không idempotent.
- Không đóng incident chỉ vì alert đã resolve; phải xác minh journey.

## 24. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ monitor process up/down | Bỏ sót Catalog/Scaffolder/TechDocs lỗi | Theo dõi workflow outcome |
| Chỉ có aggregate portal error rate | Một capability lỗi bị che bởi traffic phần còn lại | Segment theo capability/route |
| Không có owner/runbook | Alert không dẫn tới hành động | Bắt buộc owner và runbook URL |
| Page cho mọi warning | Alert fatigue | Phân loại severity và channel |
| Coi no-data là zero | False healthy | Alert riêng cho scrape/telemetry loss |
| Không theo dõi freshness | Metadata stale kéo dài | Đo source-to-entity age |
| Retry Scaffolder mù quáng | Tạo resource trùng hoặc side effect lặp | Idempotency và task-level recovery |
| Gộp discovery với processing | Điều tra sai lớp | Tách provider và entity processing |
| Không kiểm tra external API quota | Tăng retry và rate limit | Theo dõi quota/reset và concurrency |
| Scale backend mà không xem DB | Database quá tải hơn | Theo dõi critical path và pool |
| Liveness phụ thuộc mọi external service | Restart loop | Tách liveness/readiness semantics |
| Runbook chỉ ghi lý thuyết | On-call không biết cách xác minh | Có command/query, permission và expected result |
| Log toàn bộ request | Lộ secret/PII | Redaction và data minimization |
| Không review alert sau incident | Noise và detection gap lặp lại | Post-incident alert review |

## 25. Câu hỏi tự kiểm tra

1. Vì sao process up không chứng minh Backstage portal đang hoạt động tốt?
2. Phân biệt metrics, logs, traces và synthetic checks.
3. SLI khác SLO như thế nào?
4. Vì sao Catalog cần đo freshness ngoài API availability?
5. Tại sao Scaffolder cần task/step-level telemetry?
6. Những giai đoạn nào có thể làm TechDocs build/publish thất bại?
7. Làm sao phân biệt plugin lỗi với external API lỗi?
8. Vì sao login success và authorization correctness cần theo dõi riêng?
9. Severity nên dựa trên những yếu tố nào?
10. Một alert actionable cần có những thông tin gì?
11. Vì sao no-data phải được xử lý riêng?
12. Khi nào nên dùng inhibition và grouping?
13. Vì sao không nên retry tự động mọi Scaffolder task?
14. Liveness và readiness probe có mục đích khác nhau thế nào?
15. Những thông tin nào không được đưa vào logs/metrics?
16. Bằng chứng nào cho thấy incident thực sự đã phục hồi?

**Gợi ý đối chiếu:** (1) Process sống nhưng dependency hoặc workflow có thể lỗi. (2) Metrics định lượng, logs ghi sự kiện, traces theo request path, synthetic kiểm tra journey. (3) SLI là phép đo; SLO là mục tiêu cho phép đo. (4) Entity query có thể tốt trong khi metadata vẫn cũ. (5) Task gồm nhiều step và external side effect khác nhau. (6) Fetch, generator, plugin, publish, storage, indexing và render. (7) Correlate route/proxy error với external status/latency. (8) Login thành công không đảm bảo policy cấp quyền đúng. (9) Blast radius, criticality, duration, workaround và security risk. (10) Symptom, threshold, duration, impact, owner, runbook, dashboard và resolve condition. (11) Exporter/telemetry chết có thể khiến query rỗng. (12) Giảm duplicate khi alert cha đã bao phủ symptom con, không che lỗi độc lập. (13) Action có side effect có thể tạo resource trùng. (14) Liveness quyết định restart process; readiness quyết định nhận traffic. (15) Token, cookie, private key, password, PII không cần thiết và identifier cardinality cao. (16) Synthetic journey thành công, metrics phục hồi, backlog xử lý và data integrity được xác minh.

---

**Nguyên tắc vận hành:** mỗi khả năng nền tảng cần một SLI phản ánh kết quả người dùng, alert có owner và runbook cụ thể. Tách discovery khỏi processing, task khỏi từng action, login khỏi authorization và portal runtime khỏi dependency. Khi cảnh báo, xác minh impact, giảm tác động bằng hành động an toàn, kiểm tra lại journey và cập nhật runbook sau incident.
