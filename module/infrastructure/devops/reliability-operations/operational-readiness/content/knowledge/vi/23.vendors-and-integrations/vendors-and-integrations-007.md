# Đánh giá phương án thay thế, chuyển đổi hoặc giảm phụ thuộc

Một dịch vụ có thể vận hành ổn định trong thời gian dài nhưng vẫn phụ thuộc quá mức vào một nhà cung cấp, một API, một nền tảng hoặc một đối tác. Rủi ro thường chỉ lộ ra khi vendor thay đổi giá, giới hạn quota, ngừng tính năng, thay đổi hợp đồng, gặp outage kéo dài hoặc không còn đáp ứng yêu cầu bảo mật và tuân thủ. Khi đó, việc chuyển sang phương án khác có thể mất nhiều tháng vì dữ liệu khó xuất, API gắn chặt với sản phẩm, quy trình vận hành chỉ một nhóm hiểu hoặc hợp đồng không bảo đảm quyền rời đi.

Trong DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, đánh giá phương án thay thế và giảm phụ thuộc là một phần của khả năng duy trì dịch vụ dài hạn. Nhóm cần hiểu dependency nào quan trọng, rủi ro lock-in nằm ở đâu, có lựa chọn thay thế khả thi không, chi phí và rủi ro chuyển đổi là gì, và dịch vụ có thể tiếp tục hoạt động trong khi chuyển đổi hay không. Operational Readiness Review (ORR) cần xem xét cả phương án duy trì hiện tại, phương án thay thế, kế hoạch chuyển đổi và khả năng rời nhà cung cấp khi cần.

Không phải dependency nào cũng cần thay thế hoặc multi-vendor. Một dịch vụ managed có thể giảm đáng kể gánh nặng vận hành và vẫn là lựa chọn tốt nếu rủi ro được hiểu, hợp đồng phù hợp, dữ liệu có thể xuất và có kế hoạch liên tục. Mục tiêu là chọn mức phụ thuộc có chủ đích, có thể quản lý và phù hợp với rủi ro của dịch vụ.

## 1. Phân biệt thay thế, chuyển đổi và giảm phụ thuộc

Ba hướng xử lý có mục tiêu khác nhau:

| Hướng | Ý nghĩa | Ví dụ |
|---|---|---|
| Thay thế (replace) | Chuyển sang sản phẩm, nền tảng hoặc nhà cung cấp khác | Chuyển payment gateway A sang gateway B |
| Chuyển đổi (migrate) | Di chuyển workload, dữ liệu hoặc chức năng sang đích mới | Chuyển database managed sang nền tảng database khác |
| Giảm phụ thuộc (reduce dependency) | Giảm mức độ gắn chặt, phạm vi sử dụng hoặc hậu quả khi dependency lỗi | Đặt adapter, cache, queue, export pipeline hoặc chuẩn hóa dữ liệu |

Các hướng này có thể kết hợp. Một nhóm có thể trước tiên giảm coupling bằng adapter và chuẩn hóa dữ liệu, sau đó chuyển một phần workload, cuối cùng mới thay thế hoàn toàn vendor.

### Những quyết định có thể chọn

- Tiếp tục dùng nhà cung cấp hiện tại và cải thiện điều khoản hỗ trợ.
- Giảm feature hoặc API đặc thù được sử dụng.
- Thêm portability layer hoặc adapter.
- Chuyển một workload/tenant/region sang lựa chọn khác.
- Dùng nhiều provider cho những chức năng có thể tách biệt.
- Chuyển sang self-hosted hoặc open-source.
- Thay đổi kiến trúc để bỏ hẳn dependency.
- Giữ dependency nhưng chuẩn bị exit plan và diễn tập.

Không mặc định multi-vendor luôn tốt hơn. Nhiều provider có thể làm tăng chi phí, độ phức tạp, bề mặt bảo mật và số quy trình vận hành. Quyết định phải dựa trên failure mode, blast radius và khả năng thực thi.

## 2. Lập inventory dependency và mức độ gắn kết

Không thể giảm phụ thuộc nếu không biết service đang phụ thuộc vào đâu. Inventory cần bao gồm runtime dependency và operational dependency.

Ví dụ:

- Cloud compute, storage, database, network, DNS và load balancer.
- Identity provider, secrets platform, KMS và certificate authority.
- Observability, logging, tracing, alerting và paging.
- Message broker, event streaming, scheduler và workflow engine.
- Payment, email, SMS, fraud, shipping và tax provider.
- SaaS CRM, ticketing, analytics, feature flag và search.
- CI/CD, artifact registry, code signing và source control.
- Data exchange, partner API và managed file transfer.

Mỗi record nên có:

- Tên dependency, loại sản phẩm và provider.
- Service, function, team và business journey sử dụng.
- Internal accountable owner và technical contact.
- Account/tenant/region/product plan reference.
- API, SDK, protocol, schema và phiên bản đang dùng.
- Data classification và quyền truy cập được cấp.
- Availability, latency, quota, rate limit và support assumption.
- Contract term, renewal, termination và data export terms.
- Failure mode, blast radius và fallback hiện có.
- Mức độ khó thay thế và thời gian ước tính để rời đi.
- Ngày đánh giá gần nhất và người cập nhật.

### Phân biệt phụ thuộc trực tiếp và gián tiếp

Phụ thuộc trực tiếp là thành phần service gọi hoặc vận hành trực tiếp. Phụ thuộc gián tiếp có thể đến từ SDK, dịch vụ con, nền tảng cloud, nhà cung cấp hạ tầng hoặc một integration khác. Ví dụ, service gọi một SaaS API nhưng SaaS đó lại dùng một cloud region, identity provider hoặc payment processor khác.

Khi đánh giá rủi ro tập trung, cần xem cả các nhà cung cấp phụ (subprocessor/subcontractor) mà hợp đồng hoặc kiến trúc công bố. Một dịch vụ có hai vendor trực tiếp nhưng cùng phụ thuộc một cloud region vẫn có failure domain chung.

### Phân biệt dependency quan trọng với dependency phổ biến

Một thư viện được nhiều service dùng chưa chắc là dependency rủi ro cao nếu có thể thay dễ dàng. Ngược lại, một API nhỏ có thể là điểm duy nhất để xác thực, thanh toán hoặc ký artifact. Hãy đánh giá theo tác động và khả năng thay thế, không theo số lượng dòng code hay số lượng integration.

## 3. Đánh giá criticality và concentration risk

Criticality phản ánh hậu quả nếu dependency không còn khả dụng hoặc không thể tiếp tục sử dụng. Concentration risk xuất hiện khi nhiều chức năng hoặc service cùng phụ thuộc vào một provider, account, region, control plane hoặc công nghệ.

### Các chiều đánh giá

- **Business criticality:** Dependency có nằm trên hành trình cốt lõi hay không.
- **Availability impact:** Khi dependency lỗi, service ngừng hoàn toàn hay chỉ giảm một phần.
- **Data impact:** Có nguy cơ mất, sai, lộ hoặc không xuất được dữ liệu không.
- **Security/privilege:** Dependency có quyền rộng, giữ key hoặc xử lý dữ liệu nhạy cảm không.
- **Substitutability:** Có lựa chọn tương đương và đã kiểm chứng không.
- **Portability:** Workload và dữ liệu có thể chuyển đi trong thời gian chấp nhận được không.
- **Concentration:** Bao nhiêu service, region hoặc business process cùng phụ thuộc.
- **Recovery time:** Thời gian thực tế để chuyển đổi hoặc phục hồi.
- **Commercial risk:** Giá, quota, hợp đồng, renewal và support entitlement.
- **Operational burden:** Nhóm có đủ kỹ năng, trực và công cụ để vận hành lựa chọn khác không.

### Ma trận rủi ro minh họa

| Mức | Đặc điểm | Hướng xử lý |
|---|---|---|
| Critical | Single point of failure cho hành trình cốt lõi; dữ liệu khó xuất; không có fallback; thời gian thay thế dài | Cần risk owner, continuity plan, exit strategy và kiểm tra định kỳ |
| High | Nhiều service phụ thuộc; outage ảnh hưởng lớn; thay thế có thể nhưng tốn kém | Đánh giá lựa chọn thay thế, giảm coupling và kiểm thử portability |
| Medium | Có workaround hoặc lựa chọn thay thế với effort vừa phải | Duy trì inventory, contract review và kế hoạch chuyển đổi khi có trigger |
| Low | Tác động hạn chế, dữ liệu dễ xuất và có nhiều lựa chọn | Theo dõi thay đổi, tránh tạo thêm coupling không cần thiết |

Ma trận chỉ là khung tham khảo. Service owner và risk owner cần xác định tiêu chí, ngưỡng và thời hạn phù hợp với nghĩa vụ của dịch vụ.

### Tìm failure domain chung

Vẽ dependency graph và đánh dấu:

- Provider, account và tenant dùng chung.
- Region, availability zone và control plane.
- Network path, DNS, identity và certificate authority.
- Billing/quota boundary.
- Data plane và management plane.
- Support organization và escalation channel.

Hai provider khác tên có thể vẫn chia sẻ hạ tầng hoặc subprocessor. Đừng coi chúng là độc lập nếu chưa xác minh failure domain.

## 4. Xác định lý do cần thay thế hoặc giảm phụ thuộc

Một quyết định chuyển đổi nên bắt đầu từ vấn đề cần giải quyết, không bắt đầu từ tên sản phẩm mới.

Các trigger thường gặp:

- Availability hoặc support không đáp ứng SLO/RTO.
- Giá, egress fee, license hoặc quota tăng ngoài dự báo.
- Vendor thay đổi API, pricing, contract hoặc product roadmap.
- Tính năng quan trọng bị deprecated hoặc ngừng hỗ trợ.
- Data residency, privacy, compliance hoặc security requirement thay đổi.
- Có incident lặp lại do shared dependency.
- Không thể export dữ liệu hoặc restore độc lập.
- Vendor không đáp ứng support entitlement hoặc incident communication.
- Tổ chức cần giảm concentration risk hoặc phụ thuộc một region.
- Chiến lược công nghệ yêu cầu portability hoặc chuẩn hóa.

### Phân biệt triệu chứng và nguyên nhân

Một outage đơn lẻ không nhất thiết chứng minh cần thay vendor. Cần xem nguyên nhân là:

- Lỗi của provider.
- Cấu hình hoặc quota do khách hàng quản lý.
- Retry/timeout/circuit breaker chưa phù hợp.
- Network path hoặc identity integration nội bộ.
- Sử dụng API sai semantics.
- Thiếu capacity hoặc thiếu fallback.
- Hợp đồng/support plan không phù hợp với criticality.

Nếu nguyên nhân nằm ở cách tích hợp, chuyển sang vendor khác có thể chỉ mang cùng lỗi sang nơi mới. Trước khi thay thế, xác định thay đổi nào thực sự giảm rủi ro.

## 5. Xác định yêu cầu và tiêu chí đánh giá phương án

Tạo requirements trước khi so sánh sản phẩm. Tách yêu cầu bắt buộc (must-have), yêu cầu quan trọng (should-have) và điểm cộng (nice-to-have).

### Nhóm tiêu chí

| Nhóm | Câu hỏi đánh giá |
|---|---|
| Functional fit | Có hỗ trợ nghiệp vụ, API, workflow và semantics cần thiết không? |
| Compatibility | Có tương thích schema, protocol, SDK, client và integration hiện tại không? |
| Availability/resilience | Có multi-zone/region, failover, maintenance và status transparency không? |
| Performance/capacity | Latency, throughput, concurrency, quota và burst capacity có đáp ứng không? |
| Data portability | Có export đầy đủ, định dạng mở, metadata, history và deletion proof không? |
| Security | IAM, encryption, key ownership, audit, vulnerability response và tenant isolation ra sao? |
| Compliance/privacy | Data residency, retention, subprocessor, DPA và audit report có phù hợp không? |
| Operability | Monitoring, alert, runbook, backup, restore, support và troubleshooting có đủ không? |
| Migration effort | Có thể chạy song song, chuyển từng nhóm và rollback không? |
| Commercial | Pricing, egress, license, support tier, renewal và termination ra sao? |
| Vendor viability | Roadmap, financial/operational stability và support quality thế nào? |
| Exitability | Có thể rời đi trong thời gian và chi phí chấp nhận được không? |

### Must-have trước khi tính điểm

Một lựa chọn không đáp ứng yêu cầu bắt buộc về security, compliance, data residency, integrity hoặc khả năng phục hồi phải bị loại hoặc cần exception có thẩm quyền. Không để điểm số tổng cao che lấp một điều kiện bắt buộc không đạt.

### Weighted scorecard

Có thể chấm điểm từng lựa chọn theo thang 1–5 và gán trọng số:

~~~text
weighted_score = sum(criteria_score * criteria_weight)
~~~

Ví dụ minh họa:

| Tiêu chí | Trọng số | Provider A | Provider B |
|---|---:|---:|---:|
| Functional fit | 20% | 5 | 4 |
| Availability/resilience | 20% | 4 | 4 |
| Data portability | 15% | 2 | 5 |
| Security/compliance | 15% | 4 | 4 |
| Operability/support | 10% | 5 | 3 |
| Migration effort | 10% | 5 | 3 |
| TCO | 10% | 3 | 4 |

Điểm số không thay thế đánh giá định tính. Lưu giả định, nguồn bằng chứng, mức tin cậy và lý do chấm điểm. Có thể chạy sensitivity analysis để xem kết quả thay đổi thế nào khi trọng số hoặc chi phí thay đổi.

## 6. Đánh giá lựa chọn thay thế

Đánh giá vendor mới bằng một quy trình có thể tái lập, sử dụng cùng workload và tiêu chí với lựa chọn hiện tại.

### Kiểm tra năng lực kỹ thuật

- API coverage và feature parity.
- Protocol, SDK, schema và versioning.
- Latency p50/p95/p99 theo region.
- Throughput, concurrency, burst và quota.
- Retry semantics, idempotency và ordering.
- Transaction/consistency model.
- Backup, restore, export và retention.
- Multi-region, failover và recovery objective.
- Rate limit, pagination, webhook và event delivery.
- Audit log, tracing và diagnostic detail.

### Kiểm tra security và compliance

- Authentication, federation và workload identity.
- Authorization granularity và least privilege.
- Encryption at rest/in transit và key ownership.
- Tenant isolation và privileged access.
- Vulnerability disclosure và patch cadence.
- Security incident notification.
- Audit log export và retention.
- Data residency, deletion và subprocessor.
- DPA, audit report/certification và nghĩa vụ thông báo.
- Quy trình revoke credential và kết thúc hợp đồng.

### Kiểm tra vận hành và support

- Support hours và severity response target.
- Emergency contact và escalation manager.
- Maintenance notice và incident status.
- RCA/post-incident report.
- Observability integration.
- Self-service diagnostic và support portal.
- Backup/restore responsibility.
- Change/deprecation notice.
- Sandbox/test environment.
- Khả năng diễn tập failover và export.

### Proof of concept (PoC)

PoC cần kiểm chứng các tình huống đại diện cho production:

- Luồng nghiệp vụ chính.
- Peak load và burst.
- Dependency timeout và rate limit.
- Retry/duplicate delivery.
- Export/import dữ liệu và metadata.
- Failover hoặc region outage.
- Credential rotation.
- Audit/log retrieval.
- Support case hoặc incident exercise nếu có thể.

PoC không chỉ là demo thành công của vendor. Nhóm phải tự chạy test, lưu cấu hình, dataset, workload, metric và kết quả để so sánh công bằng.

## 7. Hiểu lock-in và khả năng rời đi

Vendor lock-in không chỉ nằm ở API. Nó có thể đến từ dữ liệu, công cụ, kỹ năng, hợp đồng và quy trình vận hành.

### Các dạng lock-in

- **API/feature lock-in:** Dùng tính năng proprietary không có tương đương.
- **Data lock-in:** Dữ liệu ở định dạng độc quyền, khó export hoặc thiếu metadata.
- **Workflow lock-in:** Business logic nằm trong vendor workflow, rule engine hoặc proprietary automation.
- **Identity lock-in:** User, role, token hoặc federation phụ thuộc hệ thống identity riêng.
- **Operational lock-in:** Alert, backup, restore và incident response chỉ vận hành được qua console vendor.
- **Network lock-in:** Egress, private connectivity, IP allowlist hoặc topology làm việc chuyển dữ liệu tốn kém.
- **Commercial lock-in:** Minimum commitment, renewal, termination fee hoặc data retrieval charge.
- **Skill lock-in:** Chỉ một nhóm nhỏ biết vận hành hoặc có chứng chỉ/kinh nghiệm đặc thù.

### Exitability

Exitability là khả năng rời dependency trong điều kiện có thể dự đoán: dữ liệu xuất được, workload có thể chạy ở nơi khác, quyền và contract có thể kết thúc, và nhóm có đủ kỹ năng để vận hành đích mới.

Đánh giá:

- Dữ liệu có thể export đầy đủ và theo lịch không?
- Export có bao gồm metadata, audit history, relationship và schema không?
- Export có giới hạn tốc độ, chi phí hoặc thời gian không?
- Có thể kiểm tra checksum và completeness không?
- Có thể chạy ứng dụng mà không dùng API proprietary không?
- Có thể chuyển identity, key, certificate và role không?
- Có thể giữ service hoạt động trong quá trình chuyển không?
- Có thể xóa dữ liệu tại vendor và nhận xác nhận không?
- Hợp đồng có đủ thời gian hỗ trợ chuyển đổi không?

### Exit plan phải được thử

Một điều khoản nói có thể xuất dữ liệu chưa chứng minh exitability. Cần thực hiện export mẫu, restore ở môi trường độc lập, kiểm tra metadata và đo thời gian/chi phí. Với dependency trọng yếu, diễn tập exit hoặc migration rehearsal theo chu kỳ.

## 8. Chiến lược giảm coupling trong kiến trúc

Giảm coupling giúp thay provider dễ hơn, nhưng không nên tạo abstraction chung chung che giấu các khác biệt quan trọng.

### Adapter hoặc anti-corruption layer

Đặt một interface nội bộ ổn định giữa domain service và vendor API. Adapter chuyển đổi model, error, retry và semantics của vendor sang hợp đồng nội bộ.

~~~mermaid
flowchart LR
    A[Domain Service] --> B[Internal Port / Contract]
    B --> C[Provider Adapter]
    B --> D[Alternative Adapter]
    C --> E[Provider A API]
    D --> F[Provider B API]
    G[Canonical Domain Model] --> B
~~~

Khi đổi provider, nhóm thay adapter hoặc triển khai adapter thứ hai; domain logic ít phụ thuộc hơn vào SDK và object model riêng của vendor.

### Những gì adapter cần chuẩn hóa

- Request/response model.
- Error category và retryability.
- Timeout và cancellation.
- Idempotency key.
- Rate limit và retry-after.
- Pagination và cursor.
- Event/webhook schema.
- Status mapping.
- Correlation ID và audit metadata.
- Capability differences.

Không giả vờ mọi provider có semantics giống nhau. Nếu provider B không hỗ trợ một tính năng, contract phải biểu diễn capability đó rõ ràng thay vì âm thầm bỏ qua.

### Tránh abstraction quá mức

Một interface quá tổng quát có thể làm mất tính năng quan trọng hoặc tạo nhiều nhánh cấu hình. Hãy chuẩn hóa những phần thực sự cần ổn định và giữ capability-specific extension có kiểm soát.

### Giảm coupling dữ liệu

- Dùng canonical domain model hoặc schema nội bộ.
- Tránh lưu trực tiếp vendor object làm domain source of truth.
- Lưu provider reference bên cạnh business ID.
- Có export pipeline định kỳ.
- Chuẩn hóa timestamp, currency, status và identifier.
- Lưu mapping và version schema.
- Giữ audit và event history độc lập nếu yêu cầu.

## 9. Các chiến lược giảm phụ thuộc trước khi thay vendor

Một số thay đổi có thể giảm blast radius mà không cần di chuyển ngay.

### Cache hoặc local read model

Cache hoặc read model giúp giảm số request tới vendor và duy trì khả năng đọc trong outage ngắn. Cần xác định freshness, invalidation, stale-read behavior và nguồn rebuild.

Không dùng cache làm nguồn dữ liệu chuẩn cho giao dịch nếu dữ liệu cần tính nhất quán mạnh.

### Queue và asynchronous processing

Queue có thể hấp thụ request khi vendor tạm thời không khả dụng, sau đó xử lý khi dependency phục hồi. Cần có durable storage, retention, idempotency, backpressure, dead-letter và reconciliation.

Không queue vô hạn hoặc nhận request mà không công bố trạng thái pending và giới hạn thời gian xử lý.

### Circuit breaker, timeout và bulkhead

- Timeout giới hạn thời gian chờ dependency.
- Circuit breaker ngăn gọi liên tục vào dependency đang lỗi.
- Bulkhead cô lập pool/thread/queue để một integration không làm cạn tài nguyên toàn service.
- Rate limit bảo vệ cả service và provider.

Các cơ chế này giảm tác động khi vendor lỗi nhưng không tạo ra phương án thay thế thực sự. Cần kiểm tra trạng thái phục hồi và hành vi khi circuit đóng lại.

### Giảm phạm vi feature

Nếu một chức năng phụ phụ thuộc vendor, có thể tắt hoặc degrade chức năng đó để giữ hành trình cốt lõi. Feature flag cần owner, expiry và cách khôi phục.

### Export và snapshot định kỳ

Định kỳ export dữ liệu, cấu hình, metadata và audit cần thiết sang vùng lưu trữ do tổ chức kiểm soát. Kiểm tra checksum, retention, quyền và khả năng import. Snapshot không thay thế backup/restore test.

## 10. Chọn mô hình thay thế

### Một provider với exit plan

Phù hợp khi provider đáp ứng tốt yêu cầu, chi phí vận hành multi-provider cao và rủi ro được kiểm soát bằng portability, backup, contract và rehearsal.

### Active-passive provider

Một provider xử lý chính, provider khác giữ trạng thái dự phòng. Cần đồng bộ dữ liệu, kiểm tra readiness, quota, credentials và khả năng chuyển traffic. Standby chưa được thử thường không phải fallback đáng tin.

### Active-active hoặc multi-provider

Có thể giảm phụ thuộc một provider nhưng tăng độ phức tạp về consistency, routing, conflict, billing, support và incident coordination. Chỉ dùng khi workload và semantics hỗ trợ.

### Self-hosted hoặc open-source

Có thể giảm phụ thuộc thương mại hoặc tăng quyền kiểm soát dữ liệu. Đổi lại, tổ chức chịu trách nhiệm patch, scaling, backup, upgrade, security, on-call và capacity. Cần tính tổng chi phí vận hành và kỹ năng.

### Loại bỏ dependency

Nếu chức năng không còn cần thiết hoặc có thể thay bằng capability nội bộ đơn giản, loại bỏ có thể là cách giảm rủi ro tốt nhất. Kiểm tra hidden consumer, báo cáo, audit và hợp đồng trước khi xóa.

## 11. Lập kế hoạch migration theo giai đoạn

Migration lớn nên chia thành các bước có thể quan sát, kiểm soát và dừng được. Tránh một lần cutover toàn bộ nếu có thể tách tenant, workload, data domain hoặc traffic cohort.

### Giai đoạn 1: Discover và baseline

- Lập inventory consumer, API, data flow và scheduled job.
- Xác định volume, latency, error, quota và cost hiện tại.
- Ghi semantics của API, retry, idempotency và ordering.
- Xác định data owner, retention và export format.
- Ghi các integration ẩn trong report, automation và support process.

### Giai đoạn 2: Prepare target

- Thiết lập account, network, identity, encryption và access.
- Tạo schema, mapping và adapter.
- Thiết lập monitoring, logging, alerting và backup.
- Kiểm tra quota, capacity, support plan và incident contact.
- Chạy security/compliance review.

### Giai đoạn 3: Migrate data/config

- Export từ nguồn hiện tại.
- Validate completeness, checksum và metadata.
- Import vào target.
- Đồng bộ delta trong thời gian chạy song song.
- Reconcile record count, business total và relationship.
- Kiểm tra retention, audit và deletion requirements.

### Giai đoạn 4: Dual-run hoặc shadow

Chạy target song song để so sánh kết quả. Chọn read-only/shadow khi có thể. Nếu cần dual-write, phải có idempotency, conflict policy, source of truth và cách xử lý partial success. Dual-write không tự tạo consistency.

### Giai đoạn 5: Canary cutover

Chuyển một nhóm tenant, request hoặc workload nhỏ. Theo dõi SLI, data correctness, error, latency, quota và cost. Mở rộng theo các bước sau khi gate đạt.

### Giai đoạn 6: Full cutover

- Freeze thay đổi theo kế hoạch.
- Chốt delta sync và checkpoint.
- Chuyển writer/traffic theo authority đã định.
- Xác minh business journey.
- Theo dõi stability window.
- Duy trì khả năng rollback trong giới hạn đã xác định.

### Giai đoạn 7: Decommission

- Xác nhận không còn consumer.
- Export dữ liệu và evidence cuối.
- Revoke credential và integration.
- Xóa resource theo retention/legal hold.
- Nhận xác nhận deletion nếu hợp đồng yêu cầu.
- Đóng contract/license và cập nhật inventory.

## 12. Di chuyển dữ liệu và bảo đảm tính đúng đắn

Data migration thường là phần khó nhất của vendor transition. Cần phân biệt snapshot, delta, event replay và reconciliation.

### Xác định data scope

- Business records hiện tại.
- Historical records và audit history.
- Metadata, relationship và attachment.
- User/tenant identity mapping.
- Configuration, rules và workflow.
- Event history, webhook state và cursor.
- Retention, legal hold và deletion marker.

### Phương pháp di chuyển

| Phương pháp | Khi phù hợp | Rủi ro cần kiểm soát |
|---|---|---|
| Full export/import | Dataset vừa phải hoặc có maintenance window | Thời gian downtime, snapshot consistency |
| Snapshot + delta | Dataset lớn, cần giảm downtime | Delta ordering, duplicate và checkpoint |
| Change data capture | Cần đồng bộ thay đổi liên tục | Schema evolution, lag và replay semantics |
| Event replay | Có event log đầy đủ và deterministic | Ordering, side effect và version compatibility |
| API pagination | Vendor cung cấp export API | Rate limit, cursor expiry và missing page |
| File/object transfer | Dữ liệu file lớn | Checksum, manifest, metadata và partial transfer |

### Đối soát dữ liệu

Không chỉ so sánh tổng số record. Kiểm tra:

- Count theo tenant, loại record và time range.
- Checksum/digest cho file hoặc batch.
- Foreign key/relationship và orphan record.
- Business total như amount, quantity, status.
- Duplicate và missing IDs.
- Timestamp/timezone và ordering.
- Encoding, locale, currency và decimal precision.
- Deleted/archived/legal-hold records.
- Audit history và actor attribution.

### Cutover data authority

Chỉ một hệ thống nên được xem là authoritative writer cho một domain tại một thời điểm, trừ khi kiến trúc có cơ chế conflict resolution rõ ràng. Ghi thời điểm chốt nguồn cũ, watermark cuối, writer switch và nguồn chuẩn sau cutover.

## 13. Bảo mật và danh tính trong quá trình chuyển đổi

Chuyển vendor có thể làm thay đổi identity provider, trust boundary, encryption key, network allowlist và nơi lưu dữ liệu.

Checklist:

- Xác định identity mapping giữa hai hệ thống.
- Tạo role/service account theo least privilege.
- Dùng federation/workload identity nếu hỗ trợ.
- Tạo và lưu secret trong secret manager.
- Rotate/revoke credential sau cutover.
- Chuyển encryption key theo quy trình có owner.
- Kiểm tra certificate, mTLS và trust store.
- Xác minh audit log và event retention.
- Kiểm tra data residency, subprocessors và DPA.
- Xác minh deletion, export và legal hold.

Không copy toàn bộ quyền admin từ provider cũ sang provider mới. Dùng migration như cơ hội rà soát permission và giảm privilege.

## 14. Cutover, rollback và khả năng đảo ngược

Migration cần có kế hoạch dừng và quay lại. Tuy nhiên, rollback không phải lúc nào cũng đơn giản sau khi target đã nhận write hoặc tạo side effect.

### Các chiến lược cutover

- DNS/endpoint switch.
- Load balancer weight.
- Tenant-by-tenant migration.
- Feature flag hoặc routing by cohort.
- Queue consumer switch.
- Database writer switch.
- Strangler pattern, chuyển dần từng API/operation.

### Stop condition

Định nghĩa trước:

- Error rate hoặc latency vượt ngưỡng.
- Business transaction success giảm.
- Data reconciliation mismatch.
- Duplicate/partial side effect tăng.
- Quota hoặc capacity không đủ.
- Security/authentication failure.
- Vendor/target support không phản hồi.
- Monitoring hoặc audit không đáng tin.

### Rollback cần trả lời

- Có thể chuyển traffic về provider cũ không?
- Provider cũ còn dữ liệu mới nhất không?
- Có write nào chỉ tồn tại ở target mới không?
- Có thể reverse-sync hoặc replay delta không?
- Credential và endpoint cũ còn hợp lệ không?
- Có thể rollback mà không tạo duplicate side effect không?
- Ai có quyền quyết định và thời hạn rollback là bao lâu?

Sau khi target nhận write, rollback có thể cần data reconciliation hoặc forward-fix thay vì chỉ đổi endpoint. Ghi rõ rollback boundary và thời điểm không còn có thể quay lại an toàn.

### Rollback rehearsal

Thử chuyển một cohort sang target rồi chuyển ngược trong môi trường test hoặc game day. Xác minh data delta, identity, endpoint, queue, alert và business result. Nếu không thể rollback, phải có phương án roll-forward và chấp nhận rủi ro được phê duyệt.

## 15. Đánh giá tổng chi phí sở hữu (TCO)

Giá niêm yết không phản ánh toàn bộ chi phí. Cần so sánh chi phí duy trì hiện tại, chuyển đổi và vận hành sau migration.

Các khoản chi phí:

- Subscription/license và minimum commitment.
- Compute, storage, request, transaction và data egress.
- Network/private connectivity và cross-region transfer.
- Support tier, technical account manager và premium service.
- Observability, log retention và audit export.
- Backup, restore, DR và test environment.
- Migration tooling, consulting và professional service.
- Engineering time, training và on-call coverage.
- Compliance, security assessment và legal review.
- Parallel-run/dual-run và temporary infrastructure.
- Contract termination, data retrieval và deletion.
- Opportunity cost và rủi ro downtime.

### So sánh theo thời gian

TCO nên tính theo kỳ phù hợp, ví dụ 3 năm hoặc vòng đời hợp đồng. Nêu rõ volume growth, traffic, storage retention, currency, discount, inflation và exit cost. Chạy scenario thấp/cơ sở/cao thay vì chỉ một con số.

### Chi phí ẩn

- Egress fee khi chuyển dữ liệu ra ngoài.
- API call phát sinh do retry hoặc pagination.
- Phí support ngoài giờ.
- Quota khiến phải mua tier cao hơn.
- Chi phí giữ hai provider trong migration.
- Chi phí vận hành platform tự host.
- Chi phí chuyển đổi lần nữa nếu lựa chọn mới cũng lock-in.

Không chọn giải pháp chỉ vì giá thấp nếu nó làm tăng rủi ro dữ liệu, thiếu support hoặc tạo gánh nặng trực/on-call không bền vững.

## 16. Hợp đồng, quyền dữ liệu và điều khoản thoát

Trước khi ký hoặc gia hạn, xem xét:

- Term, renewal, notice period và termination fee.
- Data ownership và quyền export.
- Export format, API, rate limit và chi phí.
- Thời gian hỗ trợ migration/transition assistance.
- Data retention sau termination.
- Deletion certification và backup expiry.
- Audit log, evidence và legal hold.
- Subprocessor và quyền thông báo thay đổi.
- SLA, support response và service credit.
- Security incident notification.
- Liability, indemnity và jurisdiction.
- Quyền sử dụng API/SDK sau khi chấm dứt.

Điều khoản cần được legal/procurement/security/data owner review theo policy tổ chức. Kỹ thuật cần cung cấp yêu cầu thực tế về format, volume, thời gian export, metadata và xác minh deletion.

### Exit clause cần khả thi về kỹ thuật

Một hợp đồng có quyền export nhưng không quy định định dạng, thời gian, rate limit hoặc hỗ trợ có thể không giúp được khi cần rời đi. Đưa yêu cầu exitability vào procurement sớm và kiểm tra bằng PoC.

## 17. Vận hành sau khi chuyển đổi

Một lựa chọn mới chỉ sẵn sàng khi đội vận hành có thể quản lý nó trong production.

Trước cutover, xác minh:

- Service catalog và dependency inventory đã cập nhật.
- Owner và on-call schedule rõ.
- Dashboard, alert, tracing và log hoạt động.
- SLI/SLO và error budget được cập nhật.
- Runbook cho timeout, quota, outage, failover và support.
- Backup/restore và retention được kiểm tra.
- Vendor contact và support entitlement hoạt động.
- Security/IAM, secret rotation và audit đã thiết lập.
- Capacity, autoscaling và quota được đo.
- Cost monitoring và budget alert có owner.
- Incident simulation và handoff đã thực hiện.

Không coi việc API trả 200 trong staging là bằng chứng operational readiness. Phải kiểm tra các tình huống lỗi, hỗ trợ ngoài giờ và recovery.

## 18. Theo dõi và trigger xem xét lại dependency

Dependency risk thay đổi khi vendor đổi giá, API, contract, ownership, region, support plan hoặc security posture. Cần có trigger tái đánh giá.

Trigger:

- SLO breach lặp lại hoặc incident lớn.
- Vendor thay đổi pricing, quota hoặc contract.
- API/SDK version bị deprecate.
- Support response không đạt.
- Security advisory hoặc breach.
- Data export/restore test thất bại.
- Tăng concentration do thêm service/region.
- Chi phí vượt budget hoặc egress tăng.
- M&A, thay đổi subprocessor hoặc data residency.
- Exit clause hoặc entitlement sắp hết hạn.

Metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| Dependency availability contribution | Mức độ dependency góp phần vào downtime |
| Incident count by provider | Incident theo vendor/provider |
| Dependency error/latency | Lỗi và độ trễ theo integration |
| Quota utilization | Mức sử dụng quota so với giới hạn |
| Cost per business transaction | Chi phí dependency trên đơn vị nghiệp vụ |
| Export/restore test success | Khả năng lấy và khôi phục dữ liệu |
| Exit readiness age | Thời gian từ lần diễn tập exit gần nhất |
| API deprecation exposure | Số consumer còn dùng API sắp ngừng |
| Unowned integration count | Integration chưa có accountable owner |
| Contract renewal horizon | Hợp đồng sắp gia hạn hoặc hết hạn |

Metric cần có owner và ngưỡng cảnh báo. Không nên tạo dashboard mà không có hành động khi một dependency trở nên rủi ro.

## 19. Runbook đánh giá và chuyển đổi dependency

### Giai đoạn A: xác định nhu cầu

1. Tạo dependency review/change record.
2. Xác định trigger và business outcome cần đạt.
3. Lập inventory consumer, data flow và owner.
4. Đánh giá criticality, concentration và lock-in.
5. Đặt must-have, should-have và constraints.
6. Xác định risk owner và decision authority.

### Giai đoạn B: đánh giá lựa chọn

1. Shortlist các phương án khả thi.
2. Kiểm tra feature, API, performance và data semantics.
3. Review security, compliance, contract và support.
4. Tính TCO và exit cost.
5. Chạy PoC cùng workload/test case.
6. Đánh giá migration effort và rollback feasibility.
7. Lưu scorecard, assumptions và recommendation.

### Giai đoạn C: chuẩn bị migration

1. Thiết kế adapter/canonical model nếu cần.
2. Chuẩn bị target, identity, network và observability.
3. Xây export/import/delta sync và reconciliation.
4. Xác định canary cohort, cutover stages và stop condition.
5. Xác định rollback boundary và forward-fix option.
6. Phê duyệt change, data/security và business impact.

### Giai đoạn D: thực thi

1. Chạy dry-run và migration rehearsal.
2. Export snapshot và xác minh checksum.
3. Đồng bộ delta và kiểm tra data correctness.
4. Chạy shadow/dual-run theo policy.
5. Chuyển canary, quan sát SLI và business outcome.
6. Tăng dần phạm vi khi gate đạt.
7. Pause/rollback nếu stop condition xuất hiện.

### Giai đoạn E: hoàn tất và thoát vendor cũ

1. Xác nhận target là authoritative system.
2. Kiểm tra không còn consumer cũ.
3. Revoke credential, webhook và integration cũ.
4. Export evidence cuối và xử lý retention/deletion.
5. Đóng contract/license theo thời hạn.
6. Cập nhật inventory, runbook, support và cost owner.
7. Theo dõi stability window và đóng action còn lại.

## 20. Ví dụ: chuyển payment integration sang provider thay thế

Một dịch vụ commerce phụ thuộc vào một payment gateway. Gateway hiện tại đáp ứng chức năng nhưng có nhiều incident timeout, support ngoài giờ hạn chế và phí theo giao dịch tăng. Nhóm đánh giá một provider khác nhưng không muốn chuyển toàn bộ thanh toán trong một lần.

**Đánh giá:** Nhóm lập inventory các payment method, currency, refund, recurring payment, webhook, reconciliation report và settlement flow. Scorecard đánh giá API semantics, idempotency, authorization/capture, refund, dispute, region, security, support và TCO. Provider mới đạt PoC cho các luồng chính nhưng có khác biệt về trạng thái pending và webhook retry.

**Giảm coupling:** Commerce service được chỉnh để dùng payment port nội bộ. Hai adapter chuyển internal payment command sang API riêng của từng provider. Domain model giữ order ID và payment operation ID; provider transaction ID được lưu như reference. Error mapping và idempotency được chuẩn hóa.

**Chuẩn bị dữ liệu và vận hành:** Nhóm không chuyển dữ liệu thẻ thô. Tokenization/credential migration được thực hiện theo khả năng và quy trình bảo mật của provider; các payment method không thể chuyển token được xử lý bằng customer re-consent hoặc flow được phê duyệt. Webhook, refund, settlement và audit được kiểm tra.

**Canary:** Một cohort nhỏ hoặc một payment method được route sang provider mới. Nhóm theo dõi authorization success, timeout, duplicate, refund, settlement mismatch, latency và cost. Traffic được tăng khi business và data owner xác nhận đối soát đạt.

**Rollback:** Nếu provider mới có lỗi, routing quay lại provider cũ chỉ với operation mới phù hợp. Payment đang pending phải được truy vấn trạng thái qua operation ID trước khi retry để tránh charge trùng. Các giao dịch đã được provider mới xử lý tiếp tục được reconcile tại nguồn tương ứng.

**Hoàn tất:** Khi mọi cohort đạt, provider mới trở thành route chính. Nhóm kiểm tra không còn consumer hoặc webhook cần provider cũ, revoke credential không dùng, hoàn tất export/audit theo hợp đồng và đóng integration cũ. Exit plan của provider mới được lưu để tránh tạo lại lock-in tương tự.

Ví dụ cho thấy chuyển vendor phải giữ semantics nghiệp vụ như authorization, capture, refund và settlement. Chỉ thay URL/API endpoint không đủ để bảo đảm giao dịch đúng.

## 21. Mẫu dependency assessment

~~~yaml
dependency_assessment:
  id: "DEP-2026-031"
  dependency: "payment-gateway"
  current_provider: "[provider A]"
  owner: "Commerce Platform"
  criticality: "critical"
  assessment_trigger:
    - "repeated availability incidents"
    - "commercial review"
  risk:
    concentration: "high"
    lock_in:
      api_semantics: "high"
      data_portability: "medium"
      operational_tooling: "medium"
      contract_exit: "under_review"
  requirements:
    must_have:
      - "payment authorization and capture"
      - "refund and settlement export"
      - "idempotency support"
      - "security and compliance approval"
    should_have:
      - "multi-region service"
      - "24x7 incident support"
  alternatives:
    - name: "[provider B]"
      poc_status: "in_progress"
      security_review: "pending"
      data_export_test: "pending"
      tco_reference: "[cost model]"
  decision:
    option: "reduce-coupling-and-migrate-by-cohort"
    approver: "[decision owner]"
    rationale: "[evidence-based rationale]"
  exit:
    export_verified: false
    consumer_inventory_complete: false
    deletion_confirmation_required: true
~~~

## 22. Mẫu migration plan

~~~yaml
dependency_migration:
  id: "MIG-2026-014"
  service: "commerce-api"
  source: "[current provider]"
  target: "[replacement provider]"
  owner: "[accountable owner]"
  change_record: "[change reference]"
  scope:
    consumers: "[consumer inventory]"
    data_domains: "[data inventory]"
    cohort_strategy: "tenant-or-payment-method"
  readiness:
    security_approved: false
    contract_approved: false
    adapter_tests_passed: false
    export_import_verified: false
    reconciliation_passed: false
    support_and_oncall_ready: false
    rollback_rehearsed: false
  cutover:
    canary_scope: "[approved cohort]"
    ramp_steps: "[approved stages]"
    stop_conditions:
      - "business success below objective"
      - "unexplained reconciliation mismatch"
      - "duplicate side effect detected"
      - "target quota or latency threshold breached"
  completion:
    target_authoritative: false
    old_consumers_removed: false
    old_credentials_revoked: false
    export_and_deletion_evidence: "[references]"
    status: "planned"
~~~

Hai mẫu trên chỉ là cấu trúc minh họa. Dùng reference có kiểm soát quyền cho hợp đồng, dữ liệu, audit và security evidence; không đưa secret hoặc dữ liệu khách hàng vào YAML.

## 23. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác minh dịch vụ hiểu dependency trọng yếu, có lựa chọn phù hợp hoặc kế hoạch giảm rủi ro, và có thể chuyển đổi mà không làm mất kiểm soát dữ liệu hay vận hành.

| Chủ đề | Bằng chứng cần xem | Câu hỏi đánh giá |
|---|---|---|
| Dependency inventory | Provider, service consumer, owner, account và criticality | Có biết service phụ thuộc vào đâu không? |
| Concentration/lock-in | Dependency graph, failure domain và lock-in assessment | Có điểm lỗi hoặc ràng buộc tập trung nào không? |
| Requirements | Must-have/should-have, constraints và scorecard | Lựa chọn thay thế được đánh giá theo tiêu chí nhất quán không? |
| Technical PoC | Workload, test dataset, latency, throughput và failure test | Phương án mới đáp ứng semantics và capacity không? |
| Security/compliance | IAM, encryption, DPA, residency, audit và subprocessor review | Lựa chọn mới có đáp ứng yêu cầu dữ liệu và bảo mật không? |
| Data portability | Export/import test, checksum, metadata và deletion process | Có thể lấy dữ liệu ra và xác minh đầy đủ không? |
| Architecture | Adapter, canonical model, capability mapping và error semantics | Domain logic có bị gắn chặt vào vendor không? |
| Migration | Phases, delta sync, cohort, cutover và stop condition | Chuyển đổi có giới hạn blast radius không? |
| Rollback/exit | Rehearsal, authoritative source và rollback boundary | Có thể dừng hoặc quay lại an toàn không? |
| TCO/commercial | Cost model, egress, support, contract và exit clause | Chi phí vòng đời và rủi ro thương mại đã được hiểu chưa? |
| Operations | Owner, on-call, dashboard, runbook, backup và support entitlement | Đội vận hành có thể hỗ trợ lựa chọn mới không? |
| Vendor closure | Consumer inventory, revoke, export, deletion và contract closeout | Có thể rời provider cũ đầy đủ không? |
| Governance | Decision record, risk owner, approval và review trigger | Ai chịu trách nhiệm quyết định và xem xét lại? |
| Exercise | PoC, migration rehearsal, rollback/exit test và incident drill | Kế hoạch đã được kiểm chứng thực tế chưa? |

### Tiêu chí sẵn sàng tối thiểu

Trước khi phê duyệt thay thế hoặc chuyển đổi dependency trọng yếu, cần chứng minh:

- Inventory và owner của mọi consumer đã đầy đủ.
- Criticality, concentration và lock-in được đánh giá.
- Requirements bắt buộc và tiêu chí so sánh được phê duyệt.
- Lựa chọn mới đã qua security/compliance và technical PoC.
- TCO bao gồm migration, dual-run, support, egress và exit cost.
- Data export/import và reconciliation đã được thử.
- Identity, secret, key, certificate và audit được chuyển an toàn.
- Adapter/canonical model và capability differences được hiểu.
- Cutover có cohort, stop condition và owner.
- Rollback boundary và phương án forward-fix được xác định.
- Runbook, monitoring, backup, support và on-call đã sẵn sàng.
- Provider cũ chỉ bị decommission sau khi consumer, data và contract được xử lý.
- Exit plan được lưu và có lịch diễn tập phù hợp với criticality.

Nếu lựa chọn mới chưa chứng minh được data portability, security hoặc khả năng vận hành, không nên chuyển dependency cốt lõi chỉ dựa trên demo hoặc giá niêm yết. Ghi nhận khoảng trống, giảm phạm vi thử nghiệm hoặc giữ phương án hiện tại với risk treatment có thời hạn.

## 24. Những sai lầm thường gặp

**Thay vendor chỉ vì một outage.** Nguyên nhân có thể nằm ở integration hoặc cấu hình nội bộ. Phân tích root cause trước khi quyết định.

**Chọn sản phẩm theo demo.** Demo không chứng minh quota, data export, failure behavior, support hoặc TCO. Chạy PoC với workload thực tế.

**Chỉ so sánh giá license.** Egress, support, dual-run, migration và on-call có thể làm TCO cao hơn. Tính toàn bộ vòng đời.

**Giả định API tương thích.** Status, retry, idempotency, ordering và error semantics có thể khác. Chuẩn hóa và kiểm thử từng hành vi.

**Tạo abstraction quá tổng quát.** Có thể che mất capability và failure mode quan trọng. Dùng contract vừa đủ và biểu diễn capability rõ.

**Dual-write không có source of truth.** Có thể tạo conflict, duplicate hoặc dữ liệu lệch. Xác định writer authority và reconciliation.

**Chỉ export dữ liệu một lần.** Delta phát sinh trong lúc migration có thể bị bỏ sót. Dùng checkpoint/delta sync và đối soát.

**Chuyển traffic mà không có rollback boundary.** Target có thể đã tạo side effect không thể đảo ngược. Xác định operation pending và phương án forward-fix.

**Giữ provider cũ vô thời hạn.** Credential, webhook và contract cũ tiếp tục tạo rủi ro và chi phí. Có decommission owner/deadline.

**Chọn multi-provider nhưng không diễn tập.** Standby có thể thiếu quota, dữ liệu hoặc quyền. Kiểm tra readiness thực tế.

**Bỏ qua support và on-call của lựa chọn mới.** Dịch vụ có thể chạy nhưng không thể được hỗ trợ khi incident. Kiểm tra entitlement và runbook.

**Không thử exit plan.** Điều khoản export có thể không khả thi trong thực tế. Đo thời gian, chi phí và completeness bằng rehearsal.

## 25. Checklist kết thúc đánh giá

Trước khi ORR xác nhận phương án thay thế, chuyển đổi hoặc giảm phụ thuộc đã sẵn sàng, hãy kiểm tra:

- Dependency inventory bao gồm runtime và operational dependencies.
- Mỗi dependency trọng yếu có owner, consumer và criticality.
- Concentration risk, shared failure domain và lock-in được đánh giá.
- Trigger và business outcome của việc thay thế/giảm phụ thuộc được xác định.
- Must-have/should-have và weighted scorecard có evidence.
- PoC kiểm tra workload, failure, performance, data và support.
- Security, privacy, compliance, residency và contract được review.
- Data portability, export/import và deletion được xác minh.
- Adapter/canonical model biểu diễn đúng capability và error semantics.
- Migration chia giai đoạn, có delta sync và reconciliation.
- Cutover cohort, stop condition và rollback boundary rõ ràng.
- Dual-write hoặc dual-run có idempotency, authority và conflict policy.
- TCO tính license, egress, support, migration, dual-run và exit cost.
- On-call, dashboard, alert, backup, restore và vendor support sẵn sàng.
- Provider cũ được decommission có kiểm soát, revoke credential và xử lý data/contract.
- Exit plan có owner và lịch rehearsal.
- Residual risk có approver, deadline và trigger đánh giá lại.

Đánh giá dependency không nhằm loại bỏ mọi nhà cung cấp mà giúp tổ chức biết mình đang đánh đổi điều gì và có thể thay đổi khi điều kiện thay đổi. Khi inventory, lock-in, data portability, contract, TCO và khả năng vận hành được xem xét cùng nhau, nhóm có thể chọn phương án phù hợp, giảm blast radius và chuyển đổi theo từng bước có thể kiểm chứng. Một dịch vụ sẵn sàng vận hành cần biết cách tiếp tục khi vendor gặp sự cố và biết cách rời dependency khi rủi ro hoặc nhu cầu kinh doanh thay đổi.
