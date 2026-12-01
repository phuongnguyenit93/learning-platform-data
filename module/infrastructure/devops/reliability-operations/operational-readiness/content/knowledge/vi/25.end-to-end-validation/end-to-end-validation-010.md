# Đánh giá lại khi kết quả chỉ dựa trên môi trường hoặc giả định không còn đúng

Một kết quả kiểm thử hoặc đánh giá chỉ đáng tin trong phạm vi điều kiện đã tạo ra nó. Một luồng nghiệp vụ có thể chạy tốt trên staging nhưng thất bại ở production vì khác cấu hình, tải, dữ liệu, quyền truy cập hoặc dependency. Một bài kiểm thử DR có thể đạt mục tiêu vào tháng trước nhưng không còn đại diện sau khi thay đổi DNS, identity provider, network topology hoặc quy trình backup. Một kết luận readiness có thể đã đúng tại thời điểm review, nhưng trở nên không còn hợp lệ khi assumption quan trọng thay đổi.

Vì vậy, end-to-end validation không kết thúc ở thời điểm test pass. Nhóm cần xác định kết quả dựa trên môi trường và giả định nào, theo dõi những điều kiện có thể làm mất hiệu lực của bằng chứng, rồi đánh giá lại khi điều kiện thực tế khác với điều kiện đã kiểm chứng. Đánh giá lại không nhất thiết có nghĩa chạy lại toàn bộ test suite. Phạm vi revalidation phải dựa trên thay đổi, rủi ro, dependency và mức độ ảnh hưởng đến kết luận trước đó.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, kết quả validation là bằng chứng để quyết định dịch vụ có sẵn sàng vận hành production hay không. Readiness bao gồm ownership, SLI/SLO, capacity, alerting, runbook, incident response, security, backup/restore và continuity. Khi môi trường hoặc assumption thay đổi, Service Owner cần xác định kết luận nào còn đáng tin, phần nào phải kiểm tra lại và ai có quyền chấp nhận rủi ro còn lại. Operational Readiness Review (ORR) cần xem tính mới, phạm vi và khả năng truy vết của evidence, thay vì chỉ đếm số test đã pass.

## 1. Vì sao phải đánh giá lại kết quả validation

Validation chứng minh một thuộc tính trong một điều kiện cụ thể. Nếu điều kiện đó thay đổi, kết quả cũ có thể không còn đại diện cho hệ thống hiện tại.

### 1.1. Kết quả test luôn gắn với điều kiện

Một kết quả có ý nghĩa khi biết:

- Phiên bản ứng dụng, image, binary hoặc artifact nào đã được kiểm tra.
- Cấu hình, feature flag và secret reference nào được sử dụng.
- Environment, region, account, cluster và network path nào tham gia.
- Dataset, volume, distribution và trạng thái dữ liệu nào được dùng.
- Dependency, vendor API, identity và DNS nào được gọi.
- Tải, concurrency, thời lượng và traffic pattern nào được mô phỏng.
- Quyền, danh tính và role nào thực hiện thao tác.
- Công cụ, phiên bản test framework và cách thu thập evidence nào được dùng.
- Assumption nào được chấp nhận vì chưa thể kiểm chứng trực tiếp.

Nếu một trong các điều kiện quan trọng thay đổi, cần đánh giá xem thay đổi đó có làm ảnh hưởng đến test objective hay không.

### 1.2. Test pass không phải cam kết vĩnh viễn

Ví dụ:

- Load test đạt 5.000 request/giây trên staging, nhưng production chuyển sang database tier nhỏ hơn.
- Restore test đạt RTO 45 phút, nhưng backup tăng gấp ba dung lượng và encryption key đã đổi.
- Synthetic test đạt ở region A, nhưng traffic sau go-live được định tuyến qua region B với private DNS khác.
- Runbook rollback được thử với schema cũ, nhưng release mới đã thêm migration không tương thích ngược.
- On-call đăng nhập được bằng SSO trong diễn tập, nhưng identity provider và recovery email đều chuyển sang cùng một failure domain.

Trong mỗi trường hợp, kết quả cũ vẫn là bằng chứng lịch sử. Điều cần xác định là nó còn đủ phù hợp để hỗ trợ quyết định hiện tại hay không.

### 1.3. Phân biệt regression, drift và invalidated evidence

- **Regression:** hành vi đã từng đạt nay bị lỗi sau một thay đổi.
- **Configuration/environment drift:** môi trường thực tế lệch khỏi cấu hình hoặc baseline đã kiểm tra.
- **Assumption invalidation:** một giả định làm nền cho kết luận không còn đúng hoặc không còn được hỗ trợ.
- **Evidence expiry:** bằng chứng quá cũ so với chu kỳ, rủi ro hoặc thay đổi của hệ thống.
- **Scope mismatch:** bằng chứng được tạo cho một phiên bản, region, tenant hoặc workload khác với phạm vi cần đánh giá.

Các trường hợp này có thể xảy ra đồng thời. Revalidation cần xác định nguyên nhân và kết luận bị ảnh hưởng, không chỉ ghi “test lại vì môi trường thay đổi”.

## 2. Phân biệt kết quả, bằng chứng và giả định

Một báo cáo validation thường trộn lẫn ba loại thông tin. Tách chúng ra giúp biết điều gì đã được chứng minh và điều gì chỉ được suy ra.

### 2.1. Kết quả (result)

Result là trạng thái quan sát được sau khi thực hiện một phép kiểm tra. Ví dụ:

- Synthetic checkout hoàn tất 20/20 lần.
- Restore database hoàn tất trong 38 phút.
- Consumer xử lý 1.200 message/giây trong 30 phút.
- Alert được gửi đến đúng on-call trong 45 giây.
- Một service identity chỉ truy cập được namespace đã chỉ định.

Result phải gắn với test ID, timestamp, version, scope và điều kiện chạy.

### 2.2. Bằng chứng (evidence)

Evidence là dữ liệu hỗ trợ việc xác nhận result, như log, metrics, trace, screenshot đã làm sạch, command output, audit record, test report, artifact digest hoặc approval record.

Evidence cần có:

- Nguồn tạo và người/automation thực hiện.
- Thời điểm và khoảng thời gian được bao phủ.
- Version và môi trường liên quan.
- Phạm vi resource, tenant, region hoặc dependency.
- Phương pháp thu thập và giới hạn quan sát.
- Tính toàn vẹn, quyền truy cập và thời hạn lưu giữ.
- Liên kết đến test case, change hoặc incident liên quan.

Một dòng “PASS” không đủ nếu không thể truy lại điều kiện và evidence gốc.

### 2.3. Assumption (giả định)

Assumption là điều được coi là đúng để tiếp tục đánh giá khi chưa có đủ bằng chứng trực tiếp. Ví dụ:

- Production sẽ có cùng network latency với môi trường kiểm thử.
- Vendor sẽ cung cấp capacity đã cam kết trong giờ cao điểm.
- DNS TTL sẽ được giữ ở giá trị đã thiết kế.
- Token của workload sẽ còn hiệu lực trong khoảng thời gian DR.
- Dataset production có phân bố gần giống dữ liệu test.
- Một thao tác rollback sẽ tương thích với schema sau migration.

Assumption cần được ghi rõ, có owner xác nhận, nguồn hỗ trợ và điều kiện khiến nó không còn đúng. Không biến assumption thành fact chỉ vì nó đã xuất hiện trong nhiều báo cáo.

### 2.4. Hypothesis và unknown

Hypothesis là lời giải thích đang được kiểm tra, ví dụ “latency tăng do database connection pool”. Unknown là thông tin chưa biết hoặc chưa thể xác minh, ví dụ “chưa có dữ liệu về peak concurrency ở region DR”.

Không ghi unknown như assumption đã được phê duyệt. Khi unknown ảnh hưởng đến một readiness gate, cần bổ sung kiểm tra, giới hạn phạm vi hoặc escalates đến người có thẩm quyền.

## 3. Xác định môi trường nào đã được kiểm chứng

Tên environment như dev, test, staging, pre-production hoặc production không mô tả đầy đủ điều kiện vận hành. Hai môi trường cùng tên staging vẫn có thể khác nhau về topology, quota, dữ liệu và quyền.

### 3.1. Các chiều so sánh môi trường

| Chiều | Cần ghi nhận | Ví dụ sai khác có thể ảnh hưởng |
|---|---|---|
| Artifact | Version, image digest, build flags, dependency lock | Test chạy binary khác production |
| Configuration | Config version, feature flags, environment variables | Timeout hoặc retry khác |
| Compute | Instance type, CPU, memory, node pool, autoscaling | Capacity test không đại diện |
| Network | Region, subnet, route, firewall, proxy, latency | Dependency path khác |
| DNS | Resolver, private/public zone, TTL, routing policy | Endpoint khác hoặc cache stale |
| Identity | IdP, role, token TTL, MFA, workload identity | Test account có quyền rộng hơn |
| Data | Volume, shape, sensitivity, retention, consistency | Test không phản ánh data skew hoặc migration |
| Dependency | Vendor tier, database version, API quota, cache | Staging dùng mock hoặc tier khác |
| Observability | Metrics, alert route, sampling, retention | Test pass nhưng không có tín hiệu production |
| Security | Policy, WAF, certificate, KMS, secret rotation | Đường truy cập hoặc TLS khác |
| Operations | On-call, runbook, approval, break-glass | Quy trình test không khả thi ngoài giờ |
| Load | RPS, concurrency, burst, duration, tenant mix | Test tải thấp hơn peak thực tế |

### 3.2. Environment parity không có nghĩa phải giống hệt

Production và staging thường khác nhau có chủ đích về dữ liệu, scale, access và isolation. Mục tiêu không phải sao chép mọi thứ, mà là xác định sai khác nào có thể làm thay đổi kết quả của test.

Ví dụ:

- Một test giao diện có thể không cần cùng số node với production.
- Một capacity test cần topology, CPU/memory limit và dependency quota đủ đại diện.
- Một access-control test cần policy tương đương nhưng dùng danh tính và resource test.
- Một restore test cần dung lượng, encryption và network path gần với tình huống DR thực.
- Một DNS failover test phải kiểm tra resolver và TTL thực tế, không chỉ file zone.

Với mỗi test objective, ghi những chiều parity bắt buộc và sai khác được chấp nhận.

### 3.3. Mô tả environment fingerprint

Một environment fingerprint có thể chứa:

- Environment ID và mục đích.
- Region, account, cluster và network identifiers.
- Artifact digest và configuration version.
- Database/schema version và migration level.
- Runtime/platform version.
- Dependency/vendor tier và endpoint class.
- Identity policy/role set.
- Feature flag snapshot.
- Dataset version hoặc data profile.
- Quota/capacity và test load profile.
- Thời điểm chụp fingerprint.

Fingerprint không cần lưu secret hoặc dữ liệu nhạy cảm. Dùng version, hash, reference và metadata đã được làm sạch.

### 3.4. Ghi sai khác và tác động

Không chỉ ghi “staging khác production”. Với mỗi sai khác, trả lời:

1. Sai khác là gì và nguồn xác nhận?
2. Test objective nào phụ thuộc vào nó?
3. Sai khác có thể làm result lạc quan hoặc bi quan hơn?
4. Có cách mô phỏng hoặc kiểm tra bổ sung không?
5. Ai chấp nhận giới hạn nếu không thể loại bỏ sai khác?

## 4. Quản lý assumption và điều kiện hiệu lực

Assumption register giúp theo dõi điều kiện chưa được chứng minh đầy đủ. Mỗi assumption cần được xem như một phần của lập luận readiness, không phải câu chú thích trong tài liệu.

### 4.1. Phân loại assumption

| Loại | Ví dụ | Evidence cần tìm |
|---|---|---|
| Workload | Peak traffic không vượt 2 lần baseline | Traffic history, forecast, load test |
| Capacity | Database chịu được 800 connection đồng thời | Load test, quota và utilization |
| Environment | Production dùng cùng runtime minor version | Deployment inventory |
| Network | RTT tới vendor dưới 80 ms | Synthetic probe từ region thực |
| Dependency | Vendor API duy trì quota 2.000 request/giây | Contract, quota dashboard, test |
| Data | Dữ liệu không có key skew lớn | Distribution analysis trên dataset phù hợp |
| Security | On-call có emergency access trong IdP outage | DR exercise, access audit |
| Operations | Runbook được thực hiện trong 15 phút | Game day hoặc timed walkthrough |
| Recovery | Backup có thể restore trong RTO | Restore test với volume đại diện |
| Governance | Approver sẵn sàng trong incident | On-call/authority roster và diễn tập |

### 4.2. Trường dữ liệu cho assumption register

| Trường | Ý nghĩa |
|---|---|
| Assumption ID | Mã duy nhất |
| Statement | Điều đang được giả định |
| Rationale/source | Lý do và nguồn hỗ trợ |
| Related validation | Test, result hoặc readiness claim phụ thuộc |
| Owner | Người chịu trách nhiệm xác nhận |
| Confidence | Mức tin cậy và căn cứ |
| Validity condition | Điều kiện để assumption tiếp tục đúng |
| Expiry/review date | Ngày phải xem xét lại |
| Trigger | Sự kiện làm assumption mất hiệu lực |
| Fallback | Hành động khi assumption không còn đúng |
| Status | Open, verified, invalidated, accepted hoặc retired |

### 4.3. Phân biệt verified assumption và accepted assumption

Khi có bằng chứng trực tiếp, assumption có thể được chuyển thành verified fact trong phạm vi evidence. Nếu không thể kiểm tra, người có thẩm quyền có thể chấp nhận phần không chắc chắn với giới hạn cụ thể. Hai trạng thái này khác nhau và cần được thể hiện rõ.

Không đánh dấu verified chỉ vì vendor hoặc một đội khác nói “đã xác nhận” nếu không có nguồn, phạm vi và thời điểm.

### 4.4. Assumption phải có trigger

Ví dụ:

- Assumption: traffic peak dưới 6.000 RPS. Trigger: forecast vượt 5.000 RPS hoặc có campaign lớn.
- Assumption: database schema tương thích ngược. Trigger: migration thay đổi column, constraint hoặc write path.
- Assumption: DNS failover hoàn tất trong 5 phút. Trigger: thay đổi TTL, resolver hoặc DNS provider.
- Assumption: on-call có quyền truy cập. Trigger: IdP, IAM role, MFA hoặc network access thay đổi.

Trigger giúp revalidation được kích hoạt theo sự kiện, không chỉ dựa vào lịch định kỳ.

## 5. Những thay đổi khiến kết quả cũ có thể mất hiệu lực

Không phải mọi thay đổi đều yêu cầu chạy lại mọi kiểm thử. Cần phân loại theo thành phần bị thay đổi và mối liên hệ với kết luận trước đó.

### 5.1. Thay đổi phần mềm và cấu hình

- Application code, runtime, library hoặc base image.
- Build flags, compiler, feature flags và environment variables.
- API contract, schema, serialization hoặc message format.
- Retry, timeout, concurrency và connection pool.
- Resource request/limit, autoscaling policy và scheduling.
- Security policy, certificate, secret hoặc encryption key.

### 5.2. Thay đổi nền tảng và môi trường

- Cloud region, instance family, node pool hoặc managed service tier.
- Kubernetes version, service mesh, ingress hoặc load balancer.
- Network route, firewall, NAT, proxy hoặc DNS resolver.
- Database engine/version, storage class hoặc replication topology.
- Identity provider, federation, MFA, role mapping hoặc token TTL.
- Observability agent, sampling, alert route hoặc retention.

### 5.3. Thay đổi workload và dữ liệu

- Traffic volume, burst pattern, tenant mix hoặc geographic distribution.
- Dataset size, cardinality, skew, retention hoặc data classification.
- Batch window, queue depth, message size hoặc consumer count.
- Transaction mix, read/write ratio hoặc hot key distribution.
- Thời hạn nghiệp vụ và deadline xử lý.

### 5.4. Thay đổi dependency và vendor

- Vendor API, quota, SLA, support tier hoặc endpoint.
- Subprocessor, region, data residency hoặc identity flow.
- Certificate chain, DNS ownership hoặc network peering.
- Vendor incident, degradation lặp lại hoặc thông báo end-of-life.
- Secondary provider, fallback path hoặc contract change.

### 5.5. Thay đổi tổ chức và vận hành

- Service Owner, on-call rotation hoặc escalation path.
- Quyền truy cập, approval authority hoặc break-glass procedure.
- Runbook, rollback sequence hoặc backup retention.
- Incident severity, SLO, RTO/RPO hoặc risk appetite.
- Tooling, ticketing, paging hoặc kênh liên lạc.

Một thay đổi nhỏ về văn bản có thể không ảnh hưởng test; một thay đổi nhỏ về role mapping hoặc DNS TTL lại có thể làm mất khả năng recovery. Đánh giá theo tác động, không chỉ theo kích thước diff.

## 6. Phân tích ảnh hưởng trước khi quyết định revalidation

Impact analysis xác định kết quả, claim và readiness gate nào phụ thuộc vào phần vừa thay đổi.

### 6.1. Truy vết từ thay đổi đến bằng chứng

~~~mermaid
flowchart TD
    A[Change / new information] --> B[Identify affected component]
    B --> C[Find assumptions and validation claims]
    C --> D{Does the change affect test conditions or outcome?}
    D -->|No, evidence supports no impact| E[Record rationale and retain evidence]
    D -->|Yes or uncertain| F[Define revalidation scope]
    F --> G[Run targeted checks]
    G --> H[Review results and residual risk]
    H --> I[Update readiness decision and evidence links]
~~~

### 6.2. Lập impact matrix

| Thay đổi | Claim có thể bị ảnh hưởng | Kiểm tra cần cân nhắc |
|---|---|---|
| Runtime nâng version | Performance, compatibility, memory | Regression, smoke, load profile, dependency compatibility |
| Database tier giảm | Capacity, latency, failover | Load/concurrency, connection pool, recovery test |
| DNS provider đổi | Resolution, failover, certificate | Authoritative/recursive test, TTL, DNSSEC, synthetic |
| IAM policy đổi | Access, deployment, incident response | Positive/negative RBAC, break-glass, audit |
| Vendor quota đổi | Throughput, error rate, retry behavior | Rate-limit test, fallback capacity, load shedding |
| Dataset tăng mạnh | Query latency, storage, backup/restore | Data-volume test, index, restore duration |
| On-call thay đổi | Incident response, escalation | Contact test, tabletop, access verification |
| Alert route đổi | Detection and paging | End-to-end alert delivery and acknowledgement |
| RTO/RPO thay đổi | Recovery readiness | Restore/failover test, capacity and data-loss analysis |

### 6.3. Xác định claim bị ảnh hưởng

Một claim là kết luận mà tổ chức đang dựa vào, ví dụ:

- Dịch vụ chịu được peak traffic dự kiến.
- Rollback hoàn tất trong 10 phút.
- On-call có thể truy cập control plane trong DR.
- Backup có thể restore trong RTO.
- Alert critical đến đúng người trong 60 giây.
- Queue được drain trong thời gian đã cam kết.

Liên kết mỗi claim với test, evidence, assumption, owner và ngày kiểm tra. Khi thay đổi tác động đến một claim, phải xác định lại mức tin cậy của claim đó.

### 6.4. Khi nào có thể giữ nguyên evidence

Có thể giữ evidence cũ nếu:

- Thay đổi không nằm trên dependency path của test objective.
- Phân tích cho thấy không ảnh hưởng input, execution hoặc expected outcome.
- Phạm vi evidence vẫn đúng với version/resource hiện tại.
- Có căn cứ kiểm chứng, không chỉ là nhận định chủ quan.
- Người có trách nhiệm review và ghi rationale.

Không cần chạy lại test chỉ để tạo timestamp mới khi điều kiện và claim không đổi. Nhưng phải ghi lý do vì sao evidence vẫn còn hợp lệ.

### 6.5. Khi nào phải coi evidence là stale hoặc invalid

Evidence cần được đánh dấu stale/invalid khi:

- Artifact hoặc cấu hình đã thay đổi theo cách có thể ảnh hưởng result.
- Môi trường thực tế lệch khỏi điều kiện test vượt tolerance.
- Assumption trọng yếu bị bác bỏ hoặc hết hạn.
- Test không bao phủ region, tenant, workload hoặc dependency hiện tại.
- Không thể xác minh nguồn hoặc tính toàn vẹn evidence.
- Control hoặc runbook đã thay đổi mà chưa được thử lại.
- Kết quả được tạo trước một incident hoặc change làm thay đổi baseline.

Stale không đồng nghĩa result cũ là sai. Nó có nghĩa result không còn đủ để hỗ trợ kết luận hiện tại.

## 7. Chọn mức độ revalidation theo rủi ro

Phạm vi đánh giá lại nên vừa đủ để khôi phục độ tin cậy cho claim bị ảnh hưởng. Chạy lại toàn bộ hệ thống trong mọi trường hợp gây lãng phí; chạy một smoke test cho thay đổi có thể ảnh hưởng dữ liệu hoặc recovery lại không đủ.

### 7.1. Các mức revalidation

| Mức | Khi dùng | Ví dụ kiểm tra |
|---|---|---|
| Level 0 — Review only | Thay đổi không ảnh hưởng test condition, có bằng chứng rõ | Review diff, cập nhật rationale và giữ evidence |
| Level 1 — Targeted check | Một thành phần hoặc một claim bị ảnh hưởng hẹp | Config validation, unit/integration smoke, permission check |
| Level 2 — Regression slice | Nhiều luồng liên quan hoặc dependency contract thay đổi | Regression theo journey, contract test, negative test |
| Level 3 — Non-functional re-test | Capacity, performance, security hoặc resilience assumption thay đổi | Load, stress, failover, restore, access-control test |
| Level 4 — End-to-end/DR revalidation | Nhiều dependency hoặc readiness claim tổng thể bị ảnh hưởng | E2E journey, game day, DR exercise, ORR re-review |

Tên level là cách tổ chức minh họa. Tổ chức có thể dùng quy trình khác nhưng cần tiêu chí rõ để chọn phạm vi.

### 7.2. Ma trận lựa chọn mức

| Đặc điểm thay đổi | Mức tối thiểu nên cân nhắc |
|---|---|
| Tài liệu hoặc metadata không ảnh hưởng hành vi | Review only |
| Config không đổi contract nhưng ảnh hưởng timeout/limit | Targeted check |
| API/schema/message contract thay đổi | Regression slice |
| Compute, database hoặc quota thay đổi | Non-functional re-test |
| IAM, DNS hoặc certificate path thay đổi | Targeted access/DNS test; mở rộng nếu recovery claim bị ảnh hưởng |
| Backup, replication hoặc restore path thay đổi | Restore/failover re-test |
| On-call, incident process hoặc paging đổi | Functional incident-response exercise |
| Nhiều failure domain hoặc DR topology đổi | End-to-end/DR revalidation |

Nếu thay đổi có thể ảnh hưởng data integrity, security, safety hoặc khả năng phục hồi mà chưa rõ phạm vi, chọn mức kiểm tra đủ mạnh hoặc escalates để người có thẩm quyền quyết định.

### 7.3. Không dùng risk score để bỏ qua control bắt buộc

Một điểm likelihood thấp không cho phép bỏ qua kiểm tra bảo mật hoặc data integrity bắt buộc. Tuân thủ policy, regulatory requirement và safety gate trước; risk-based scope dùng để bổ sung mức độ kiểm tra trong phần còn lại.

## 8. Quy trình đánh giá lại có kiểm soát

Một quy trình revalidation nên tạo ra quyết định có thể truy vết: vì sao phải đánh giá lại, claim nào bị ảnh hưởng, kiểm tra gì được chạy và evidence nào thay thế hoặc bổ sung cho kết quả cũ.

### Bước 1 — Ghi nhận trigger

Trigger có thể là change request, incident, vendor notice, drift alert, assumption expiry, audit finding, SLO breach hoặc review định kỳ. Ghi nguồn, thời điểm, owner và phạm vi.

### Bước 2 — Xác định baseline trước thay đổi

Thu thập artifact version, config, environment fingerprint, dataset, dependency, workload profile và evidence đang được dùng. Không chỉnh sửa hoặc ghi đè evidence lịch sử.

### Bước 3 — Truy vết assumption và claim

Tìm các claim phụ thuộc vào điều kiện vừa thay đổi. Xác định assumption còn đúng, bị invalidated hay chưa đủ thông tin.

### Bước 4 — Đánh giá tác động và rủi ro

Phân tích likelihood, impact, blast radius, reversibility, data/security implications và SLO/RTO/RPO. Xác định có readiness gate nào bị ảnh hưởng.

### Bước 5 — Chọn scope revalidation

Chọn Level 0–4 hoặc quy trình tương đương. Ghi test case, environment, data, owner, expected result, stop condition và evidence cần thu.

### Bước 6 — Chuẩn bị điều kiện an toàn

Xác minh quyền, test data, backup, quota, monitoring, test window, rollback và thông báo các đội liên quan. Với test có tác động, cần approval và abort criteria.

### Bước 7 — Thực hiện và ghi kết quả

Chạy targeted tests, regression slice hoặc E2E/DR test. Ghi version, fingerprint, timestamp, input, output, deviation và limitation.

### Bước 8 — Đánh giá kết quả

So sánh với acceptance criteria. Phân loại PASS, FAIL, BLOCKED hoặc INCONCLUSIVE. Không tự coi test bị chặn là pass.

### Bước 9 — Cập nhật risk và readiness decision

Đánh dấu evidence cũ vẫn hợp lệ, được thay thế hoặc stale. Cập nhật assumption, risk register, action và readiness gate.

### Bước 10 — Phê duyệt và theo dõi

Service Owner và approver phù hợp xác nhận kết luận. Đặt trigger và ngày xem xét tiếp theo cho các assumption còn mở.

## 9. Xác định điều kiện và acceptance criteria cho revalidation

Nếu không xác định trước điều gì được coi là đạt, nhóm có thể điều chỉnh tiêu chí sau khi thấy kết quả hoặc chỉ chạy test cho đến khi pass.

### 9.1. Mỗi test cần có test contract

Test contract nên nêu:

- Objective/claim cần xác minh.
- Scope service, region, tenant, resource và dependency.
- Artifact/config/environment fingerprint.
- Dataset và workload profile.
- Preconditions và quyền cần có.
- Steps hoặc test harness version.
- Expected result và threshold.
- Timeout, stop condition và failure handling.
- Evidence source và retention.
- Owner, reviewer và approver.

### 9.2. Giữ nguyên acceptance criteria hoặc giải thích thay đổi

Nếu SLO, RTO, RPO hoặc business requirement thay đổi, không chỉ sửa threshold trong test report. Cần có business/service owner phê duyệt, ghi lý do và đánh giá lại các kết luận phụ thuộc.

Ví dụ: nếu latency target nới từ 500 ms lên 800 ms, kết quả load test cũ có thể đạt theo tiêu chí mới nhưng không có nghĩa hiệu năng đã cải thiện. Cần ghi rõ đây là thay đổi yêu cầu và xem tác động đến trải nghiệm người dùng.

### 9.3. Kiểm tra dữ liệu và tính đại diện

Test data cần đại diện về:

- Volume và growth.
- Cardinality, skew và hot key.
- Null, missing, malformed và boundary values.
- Tenant distribution và permission patterns.
- Retention, encryption và data classification.
- Historical state, duplicate và late-arriving events.

Nếu dùng dữ liệu tổng hợp, ghi cách tạo và các đặc điểm không được mô phỏng. Không dùng dữ liệu production nhạy cảm ngoài chính sách.

## 10. Xác minh lại trong production một cách an toàn

Một số thuộc tính chỉ có thể xác nhận trong môi trường production hoặc qua traffic thực. Revalidation trong production phải giới hạn blast radius, bảo vệ dữ liệu và có tiêu chí dừng.

### 10.1. Các phương pháp kiểm tra an toàn

- Read-only query trên resource đã xác định.
- Synthetic transaction bằng tenant/test account được phê duyệt.
- Canary traffic hoặc progressive rollout.
- Shadow traffic không tạo side effect.
- Feature flag giới hạn theo tenant hoặc tỷ lệ.
- Sampling metrics và trace đã loại bỏ dữ liệu nhạy cảm.
- Permission check với resource test.
- DNS/TLS check từ region và network thực.
- Restore test trên isolated target.

Không chạy test phá hủy trên dữ liệu production chỉ để lấp evidence gap. Nếu không thể kiểm tra trực tiếp, ghi giới hạn, dùng môi trường đại diện và xác định residual risk.

### 10.2. Stop condition cho production validation

Trước khi chạy, định nghĩa:

- Error rate hoặc latency vượt ngưỡng nào thì dừng.
- CPU, memory, connection, queue age hoặc quota nào là giới hạn.
- Có dấu hiệu data inconsistency hoặc duplicate thì xử lý ra sao.
- Ai có quyền pause/rollback.
- Kill switch và cách xác minh đã dừng.
- Thời gian tối đa của test.
- Kênh liên lạc và incident owner.

### 10.3. Không nhầm synthetic pass với end-to-end readiness

Synthetic có thể chứng minh một luồng mẫu hoạt động nhưng không kiểm tra mọi tenant, dữ liệu, quota, permission hoặc side effect. Kết hợp với business metrics, logs, dependency health và user-impact signals để đưa ra kết luận.

## 11. Ví dụ: revalidation sau khi database tier thay đổi

Một load test trước đây đạt mục tiêu trên database tier lớn. Trước go-live, hạ tầng thay sang tier nhỏ hơn để tối ưu chi phí.

### 11.1. Kết quả và assumption cũ

- Test result: checkout chịu 4.500 RPS trong 45 phút.
- Database: 16 vCPU, connection limit 1.000.
- Application pool: tối đa 40 connection mỗi replica.
- Assumption: production database có ít nhất 16 vCPU và đủ connection headroom.
- Claim: hệ thống đáp ứng peak forecast 4.000 RPS mà không vi phạm latency SLO.

### 11.2. Thay đổi

Database production được đổi sang 8 vCPU, connection limit 500. Assumption về compute và connection headroom không còn đúng. Không thể dùng load test cũ làm bằng chứng đầy đủ cho capacity claim.

### 11.3. Impact analysis

- Connection pool tổng có thể vượt giới hạn database khi autoscaling.
- Query latency có thể tăng và làm consumer giữ connection lâu hơn.
- Retry có thể tăng tải khi database chậm.
- Backup/restore duration có thể thay đổi do tier và storage throughput.
- RTO có thể bị ảnh hưởng nếu restore hoặc failover chậm hơn.

### 11.4. Revalidation plan

1. Xác minh production-like tier, connection limit và số replica tối đa.
2. Tính tổng connection từ application, worker và admin tool.
3. Chạy load test với workload mix và peak profile đại diện.
4. Kiểm tra connection saturation, query latency, lock wait và error rate.
5. Thử scale consumer và autoscaling trong giới hạn.
6. Kiểm tra degraded mode khi database gần quota.
7. Thực hiện restore test nếu thay đổi ảnh hưởng storage/recovery.

### 11.5. Kết luận mẫu

Nếu test đạt trong giới hạn mới, cập nhật evidence và claim với fingerprint mới. Nếu chỉ đạt khi giảm concurrency hoặc giới hạn traffic, ghi guardrail vào rollout plan và risk register. Nếu không đạt, cần tăng capacity, tối ưu workload hoặc điều chỉnh phạm vi go-live qua đúng thẩm quyền.

## 12. Ví dụ: revalidation sau thay đổi identity và DNS

Một DR exercise trước đây chứng minh on-call có thể truy cập cluster dự phòng bằng SSO và private DNS. Sau đó tổ chức thay identity provider, chuyển private zone sang DNS provider mới và cập nhật VPN resolver.

### 12.1. Evidence cũ

- SSO login thành công trong exercise.
- MFA và role mapping cho cloud account DR hoạt động.
- Private hostname phân giải đúng từ VPN.
- On-call truy cập được Kubernetes API và dashboard.

### 12.2. Assumption bị ảnh hưởng

- Federation metadata và issuer vẫn tương thích.
- MFA recovery path không phụ thuộc cùng IdP.
- DNS resolver của VPN forward đến private zone đúng.
- Certificate trust và hostname của control plane không thay đổi.
- Break-glass access có thể dùng khi IdP chính down.

### 12.3. Revalidation

- Kiểm tra SSO, MFA, role mapping và workload identity.
- Kiểm tra break-glass theo quy trình, audit và thu hồi.
- Query authoritative và recursive DNS từ VPN, bastion và region DR.
- Kiểm tra TLS certificate, endpoint và clock synchronization.
- Truy cập cluster bằng danh tính đúng scope.
- Thực hiện một thao tác read-only và xác minh audit log.
- Diễn tập một phần incident path khi primary IdP hoặc resolver không khả dụng trong môi trường kiểm soát.

Một lần đăng nhập thành công từ laptop không đủ để kết luận toàn bộ DR access path vẫn đạt.

## 13. Ví dụ: revalidation sau khi vendor API đổi quota

Một integration test trước đây pass với quota 1.500 request/giây. Vendor thông báo giảm quota xuống 900 request/giây và áp dụng giới hạn theo tenant.

### 13.1. Claim bị ảnh hưởng

- Integration đáp ứng peak request rate.
- Retry không làm tăng tải vượt quota.
- Queue drain trong thời gian mục tiêu.
- Tenant lớn không làm tenant khác bị starvation.

### 13.2. Revalidation cần thực hiện

- Cập nhật quota model theo tenant và API endpoint.
- Chạy load test với tenant mix thực tế.
- Tạo rate-limit response và kiểm tra Retry-After/backoff.
- Xác minh circuit breaker và admission control.
- Kiểm tra backlog age, drain time và DLQ.
- Thử vendor outage hoặc throttling trong môi trường mô phỏng.
- Xác minh alert và runbook khi quota bị giảm.

Nếu fallback provider không hỗ trợ cùng loại transaction, không kết luận rủi ro đã được loại bỏ. Cần ghi residual risk và giới hạn chức năng.

## 14. Theo dõi drift và trigger revalidation

Đánh giá lại hiệu quả hơn khi tổ chức phát hiện drift liên tục thay vì đợi đến kỳ ORR tiếp theo.

### 14.1. Drift detection

Có thể theo dõi:

- Artifact/config version so với baseline.
- Infrastructure-as-code drift.
- Runtime, node, database và managed service version.
- IAM role, policy, group mapping và credential age.
- DNS record, TTL, resolver và certificate.
- Quota, capacity, autoscaling và traffic profile.
- Vendor status, API schema và support tier.
- Runbook version, on-call owner và escalation contact.
- Backup policy, retention, encryption key và restore result.

Drift alert cần có severity và owner. Không phải mọi drift đều là incident; nhưng drift trên một assumption trọng yếu có thể làm evidence stale.

### 14.2. Trigger matrix

| Trigger | Tác động cần xem | Hành động ban đầu |
|---|---|---|
| Release/runtime change | Compatibility, performance, security | Trace claim và chọn regression slice |
| Config/feature flag change | Behavior, timeout, access, traffic | Diff config và targeted validation |
| Infrastructure resize | Capacity, latency, recovery | Load/capacity test |
| Data growth/schema migration | Query, consistency, backup/restore | Data profile, migration và restore test |
| IAM/SSO/MFA change | AuthN/AuthZ, emergency access | Access test và break-glass review |
| DNS/network change | Resolution, routing, failover | Multi-region DNS/network validation |
| Vendor API/quota change | Throughput, retry, fallback | Contract/load test và risk update |
| Alert/on-call change | Detection, escalation | End-to-end paging test |
| Incident/postmortem | Assumption hoặc control bị bác bỏ | Reassess affected claims và actions |
| SLO/RTO/RPO change | Acceptance criteria | Review requirement và test scope |
| Evidence expiry | Confidence/freshness | Review hoặc re-run theo risk |

### 14.3. Scheduled review và event-driven review

Scheduled review phù hợp với assumption ít biến động hoặc evidence assurance có chu kỳ. Event-driven review phù hợp với thay đổi code, config, vendor, topology, access hoặc incident. Dùng cả hai: lịch định kỳ để bắt những thay đổi không được phát hiện tự động, trigger sự kiện để phản ứng nhanh.

Không đặt một chu kỳ duy nhất cho mọi evidence. Backup restore, emergency access, certificate, vendor assurance và load profile có tốc độ thay đổi khác nhau.

## 15. Quản lý evidence version và traceability

Revalidation phải bổ sung lịch sử, không ghi đè bằng chứng cũ. Điều này giúp biết kết luận nào được đưa ra tại từng thời điểm và vì sao.

### 15.1. Evidence record

Một evidence record nên có:

- Evidence ID và test ID.
- Claim hoặc requirement được hỗ trợ.
- Artifact/config/environment fingerprint.
- Dataset/workload profile.
- Test tool/version và command/pipeline reference.
- Started/finished timestamp.
- Actor/automation identity.
- Result, threshold và deviations.
- Evidence URI hoặc artifact reference.
- Reviewer/approver.
- Validity status và expiry/review date.

### 15.2. Trạng thái evidence

| Trạng thái | Ý nghĩa |
|---|---|
| Current | Điều kiện và scope còn phù hợp với claim hiện tại |
| Needs review | Có trigger hoặc thay đổi cần phân tích |
| Stale | Evidence quá cũ hoặc không còn đủ đại diện |
| Invalidated | Điều kiện nền tảng đã thay đổi khiến evidence không hỗ trợ claim hiện tại |
| Superseded | Có evidence mới thay thế; bản cũ giữ để truy vết |
| Inconclusive | Kết quả không đủ để kết luận |
| Failed | Test không đạt acceptance criteria |

Không xóa evidence stale hoặc invalidated. Đánh dấu trạng thái, lý do và liên kết đến revalidation record.

### 15.3. Liên kết change, incident và readiness claim

Một chuỗi traceability hữu ích:

~~~text
Change / Incident / Vendor notice
    -> Affected component
    -> Assumption and readiness claim
    -> Test cases selected
    -> Environment fingerprint
    -> Result and evidence
    -> Risk/decision update
    -> Owner and approval
~~~

Nếu không thể truy từ change đến claim và evidence, khó xác định phạm vi revalidation và khó giải thích quyết định go-live.

## 16. Quyết định readiness sau khi đánh giá lại

Kết quả revalidation cần được chuyển thành quyết định rõ ràng. Test pass không tự động đồng nghĩa mọi risk đã được chấp nhận; test fail không nhất thiết có nghĩa phải dừng toàn bộ dịch vụ nếu có thể giới hạn scope theo policy.

### 16.1. Các trạng thái quyết định

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Pass / evidence current | Claim được hỗ trợ trong scope đã định | Giữ readiness conclusion |
| Pass with guardrails | Đạt khi có giới hạn đo được | Ghi guardrail, owner và trigger |
| Conditional / pending | Cần evidence hoặc action trước khi mở rộng | Giữ gate chưa hoàn tất hoặc giới hạn rollout |
| Fail | Không đạt acceptance criteria | Khắc phục và revalidate |
| Inconclusive | Không đủ dữ liệu hoặc test bị gián đoạn | Bổ sung dữ liệu/test; không coi là pass |
| Accepted residual risk | Có rủi ro còn lại được authority chấp nhận | Ghi rationale, scope, expiry và review trigger |
| Blocked | Không thể test do dependency, access hoặc safety | Xử lý blocker hoặc quyết định ngoại lệ đúng thẩm quyền |

### 16.2. Khi nào cần quay lại ORR

Escalate hoặc mở lại ORR khi:

- Thay đổi làm mất hiệu lực một readiness gate.
- SLI/SLO, RTO/RPO hoặc requirement không còn đạt.
- Control bắt buộc chưa được xác minh.
- Risk vượt appetite hoặc acceptance hết hạn.
- Dependency critical thay đổi failure mode.
- Incident cho thấy assumption hoặc evidence trước đó sai.
- Owner hoặc authority không còn phù hợp.

Một thay đổi hẹp có thể được xử lý bằng targeted review nếu governance cho phép. Không tự bỏ qua ORR gate đã được tổ chức quy định.

### 16.3. Quyết định phải nêu giới hạn

Kết luận cần nêu:

- Claim nào được xác nhận.
- Claim nào chỉ đúng trong scope cụ thể.
- Evidence nào current, stale hoặc invalidated.
- Assumption nào còn mở.
- Guardrail và residual risk.
- Người phê duyệt và thời hạn.
- Trigger khiến quyết định phải được xem lại.

## 17. Runbook khi phát hiện assumption không còn đúng

Runbook này giúp Service Owner hoặc on-call xử lý khi phát hiện môi trường thực tế lệch khỏi điều kiện đã kiểm chứng.

### Bước 1 — Ghi nhận thay đổi hoặc tín hiệu

Tạo change/risk/revalidation record từ drift alert, incident, vendor notice hoặc review. Ghi timestamp, nguồn và owner.

### Bước 2 — Xác định phạm vi

Xác định service, region, tenant, dependency, artifact và claim có thể bị ảnh hưởng. Không giả định mọi kết quả đều invalid.

### Bước 3 — Bảo toàn evidence cũ

Giữ test report, environment fingerprint và assumption snapshot. Đánh dấu Needs review hoặc Stale nếu cần; không ghi đè.

### Bước 4 — Đánh giá rủi ro tức thời

Nếu có nguy cơ ảnh hưởng người dùng hoặc dữ liệu, áp dụng guardrail đã phê duyệt: giới hạn traffic, pause rollout, disable feature hoặc tăng giám sát. Escalate khi vượt authority.

### Bước 5 — Chọn phạm vi revalidation

Dùng impact matrix và risk tier để chọn review only, targeted test, regression, non-functional test hoặc E2E/DR revalidation.

### Bước 6 — Chuẩn bị và thực hiện

Xác nhận environment, data, access, test window, acceptance criteria, stop condition và recovery plan. Lưu evidence theo test contract.

### Bước 7 — Đánh giá và cập nhật quyết định

Phân loại kết quả, cập nhật claim, assumption, risk register và readiness status. Ghi rõ phần chưa kiểm chứng.

### Bước 8 — Phê duyệt và theo dõi

Lấy approval theo policy, gán owner/deadline cho action và thiết lập trigger revalidation tiếp theo.

## 18. Bằng chứng trong Operational Readiness Review

ORR cần xác minh kết quả validation còn phù hợp với phiên bản, môi trường và điều kiện production hiện tại. Review phải thấy được cách tổ chức phát hiện assumption hết hiệu lực, truy vết claim và chọn phạm vi kiểm tra lại.

| Hạng mục | Bằng chứng cần xem | Câu hỏi readiness |
|---|---|---|
| Validation inventory | Danh sách claim, test và owner | Biết kết luận readiness dựa trên test nào không? |
| Environment fingerprint | Artifact, config, topology, data, identity và dependency | Điều kiện test có đại diện cho production không? |
| Assumption register | Statement, owner, confidence, trigger và expiry | Các giả định quan trọng có được quản lý không? |
| Change/drift detection | Change record, drift alert, vendor notice | Tổ chức có phát hiện điều kiện thay đổi không? |
| Impact analysis | Dependency map, claim mapping và impact matrix | Biết phần evidence nào bị ảnh hưởng không? |
| Revalidation policy | Risk tier, level và acceptance criteria | Phạm vi re-test có tương xứng với rủi ro không? |
| Test execution | Test contract, version, timestamp, result và logs | Test có thể tái lập và truy vết không? |
| Evidence lifecycle | Current/stale/invalidated/superseded status | Evidence cũ có được quản lý thay vì ghi đè không? |
| Production verification | Canary, synthetic, SLI và stop conditions | Có xác minh thực tế mà giới hạn blast radius không? |
| Risk and decision | Residual risk, guardrails, authority và expiry | Quyết định có căn cứ và đúng thẩm quyền không? |
| Action tracking | Owner, deadline, closure evidence | Gap sau revalidation có được xử lý không? |
| Governance | ORR re-review trigger và approval record | Khi nào phải mở lại readiness decision đã rõ chưa? |

### Checklist readiness

- [ ] Mỗi readiness claim có test, evidence, owner và scope.
- [ ] Evidence có artifact/config/environment fingerprint và timestamp.
- [ ] Assumption được ghi riêng với fact và có owner/trigger/expiry.
- [ ] Environment parity được đánh giá theo từng test objective.
- [ ] Có inventory các thay đổi có thể làm kết quả mất hiệu lực.
- [ ] Change, incident, vendor notice và drift có thể kích hoạt revalidation.
- [ ] Có impact matrix liên kết component, assumption và claim.
- [ ] Có tiêu chí chọn targeted, regression, non-functional hoặc E2E/DR test.
- [ ] Acceptance criteria được phê duyệt và không thay đổi ngầm.
- [ ] Production validation có guardrail, abort condition và rollback.
- [ ] Evidence cũ được giữ và đánh dấu stale/invalidated khi cần.
- [ ] Kết quả inconclusive/blocked không bị coi là pass.
- [ ] Residual risk có owner, authority, guardrail và expiry.
- [ ] Readiness decision có thể được mở lại khi trigger xảy ra.
- [ ] Action sau revalidation có owner, deadline và closure evidence.

Nếu một readiness claim quan trọng chỉ dựa trên môi trường khác biệt hoặc assumption đã bị bác bỏ, claim đó không còn đủ bằng chứng để giữ nguyên kết luận. ORR cần yêu cầu revalidation, giới hạn phạm vi triển khai hoặc chuyển rủi ro đến đúng authority trước khi cho phép tiếp tục.

## 19. Những sai lầm thường gặp

- **Coi test pass là đúng mãi mãi:** môi trường, dữ liệu và dependency thay đổi. Gắn evidence với fingerprint và validity condition.
- **Chỉ so sánh tên environment:** hai staging environment có thể khác topology và quota. So sánh các chiều ảnh hưởng test objective.
- **Không ghi assumption:** kết luận phụ thuộc điều chưa chứng minh nhưng không ai theo dõi. Dùng assumption register có owner và trigger.
- **Chạy lại mọi test sau mọi thay đổi:** tốn thời gian và tạo nhiễu. Dùng impact analysis để chọn phạm vi.
- **Chỉ chạy smoke test cho thay đổi lớn:** không phát hiện capacity, security hoặc recovery regression. Chọn mức revalidation theo risk.
- **Đánh dấu evidence cũ là pass mà không review:** mất khả năng phân biệt current với stale. Quản lý evidence lifecycle.
- **Ghi đè report cũ:** mất lịch sử và không giải thích được quyết định trước. Version hóa evidence.
- **Thay acceptance criteria sau khi thấy kết quả:** tạo kết luận thiên lệch. Phê duyệt thay đổi requirement và ghi rationale.
- **Dùng test data không đại diện:** bỏ sót skew, volume và edge case. Ghi data profile và giới hạn.
- **Không xét dependency gián tiếp:** vendor, DNS, identity hoặc KMS có thể thay đổi đường chạy. Dùng dependency map.
- **Không revalidate sau incident:** incident có thể bác bỏ assumption cũ. Liên kết postmortem với claim và test.
- **Chỉ dựa vào vendor statement:** thông tin có thể không đúng scope hoặc đã cũ. Kiểm tra thời hạn và bằng chứng độc lập.
- **Coi inconclusive là pass:** test bị chặn không chứng minh readiness. Ghi rõ trạng thái và action.
- **Không đặt trigger cho lần đánh giá tiếp theo:** assumption tiếp tục tồn tại dù điều kiện thay đổi. Gắn trigger, review date và owner.
- **Không cập nhật readiness decision:** test mới pass nhưng risk register và ORR vẫn dùng kết luận cũ. Đồng bộ evidence, risk và approval.

Đánh giá lại khi môi trường hoặc assumption thay đổi giúp duy trì độ tin cậy của kết luận readiness theo thời gian. Khi result được gắn với fingerprint, assumption có owner và trigger, change được truy vết đến claim, và phạm vi revalidation được chọn theo rủi ro, tổ chức có thể giữ lại bằng chứng còn hợp lệ đồng thời phát hiện sớm phần đã mất hiệu lực. ORR dựa trên evidence current, decision log và residual risk rõ ràng sẽ đưa ra quyết định triển khai và bàn giao production có căn cứ hơn.
