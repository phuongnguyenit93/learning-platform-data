# Nhận diện phụ thuộc dùng chung và phạm vi lan truyền

Trong **DEVOPS_ALERTING_STRATEGY**, một dịch vụ chạy ở nhiều vùng (region) không đồng nghĩa mọi thành phần đều độc lập theo vùng. Các region có thể cùng phụ thuộc vào DNS, identity provider, KMS, control plane, hệ thống cấu hình, message broker, data store, network backbone hoặc nhà cung cấp SaaS. Khi một phụ thuộc dùng chung gặp sự cố, nhiều dịch vụ và nhiều region có thể suy giảm gần như đồng thời.

Muốn thiết kế cảnh báo đáng tin cậy, cần nhận diện **shared dependency**, hiểu nó nằm trong failure domain nào, xác định đường lan truyền tới dịch vụ và người dùng, rồi đặt cảnh báo ở cả cấp dependency lẫn cấp service/region. Mục tiêu là phát hiện một nguyên nhân chung mà không bỏ qua tác động riêng từng vùng, tránh tạo hàng loạt page trùng lặp và không giả định failover luôn loại bỏ được rủi ro.

## 1. Shared dependency là gì?

Shared dependency là một thành phần hoặc năng lực mà nhiều dịch vụ, workload hoặc region cùng sử dụng. Nó có thể được chia sẻ theo nhiều cách:

- **Dùng chung một instance:** nhiều dịch vụ gọi cùng một database, broker, identity endpoint hoặc cluster.
- **Dùng chung control plane:** mỗi region có data plane riêng nhưng việc quản trị, cấp cấu hình, cấp credential hoặc điều phối vẫn phụ thuộc một control plane chung.
- **Dùng chung nhà cung cấp:** nhiều region gọi cùng một SaaS, payment gateway, DNS provider hoặc API bên ngoài.
- **Dùng chung lớp nền:** các region có thể tách application nhưng cùng dùng network backbone, KMS root, certificate authority, artifact registry hoặc hệ thống secrets.
- **Dùng chung dữ liệu hoặc trạng thái:** các region có database replicated, global cache, shared queue hoặc một nguồn dữ liệu trung tâm.

Một dependency không cần nằm trên cùng một máy để tạo thành rủi ro dùng chung. Hai endpoint khu vực có thể cùng phụ thuộc một control plane hoặc một nhà cung cấp ở phía sau. Ngược lại, cùng tên sản phẩm không có nghĩa là cùng failure domain nếu mỗi region có instance, credential, network và vận hành độc lập.

### Các ví dụ thường gặp

| Nhóm dependency | Ví dụ | Dịch vụ có thể bị ảnh hưởng |
|---|---|---|
| Identity và access | OIDC provider, LDAP, token introspection, authorization service | Login, API authentication, admin console, background jobs |
| DNS và traffic management | Authoritative DNS, global load balancer, service discovery | Nhiều API và ứng dụng không phân giải hoặc định tuyến được |
| Cryptography và secrets | KMS, HSM, secrets manager, certificate authority | Dịch vụ không giải mã, ký token, lấy secret hoặc gia hạn certificate |
| Data và messaging | Global database, shared cache, Kafka/Pulsar, schema registry | Nhiều luồng đọc/ghi, event processing và transaction |
| Platform/control plane | Kubernetes management plane, cloud API, deployment/config service | Provisioning, rollout, autoscaling, thay đổi hạ tầng |
| External provider | Payment gateway, email/SMS, fraud detection, SaaS API | Thanh toán, thông báo, kiểm tra rủi ro hoặc nghiệp vụ tích hợp |
| Network và connectivity | WAN, transit gateway, private link, firewall policy | Kết nối giữa region và tới dependency bên ngoài |

## 2. Phân biệt shared dependency với dependency theo vùng

Để đánh giá phạm vi lan truyền, cần biết dependency có thật sự dùng chung hay chỉ có cùng loại.

| Mô hình | Đặc điểm | Rủi ro chính |
|---|---|---|
| Một dependency toàn cục | Nhiều region gọi cùng endpoint hoặc cùng backend | Một lỗi có thể ảnh hưởng đồng thời nhiều region |
| Mỗi region có dependency riêng | Mỗi region có instance và dữ liệu riêng, ít phụ thuộc chéo | Lỗi thường giới hạn trong một region, nhưng có thể mất dự phòng nếu nhiều region lỗi |
| Active-active với trạng thái dùng chung | Nhiều region phục vụ traffic nhưng ghi vào một datastore/broker hoặc trạng thái toàn cục | Sự cố dữ liệu hoặc dependency có thể lan rộng và khó failover |
| Active-passive | Một region chính, region khác chờ tiếp quản | Lỗi ở dependency chung hoặc replication có thể làm cả hai không sẵn sàng |
| Hybrid | Một số dependency global, một số regional, một số được replicate | Phạm vi ảnh hưởng phụ thuộc từng đường request và chế độ failover |

Không suy ra topology từ sơ đồ ứng dụng ở mức khái quát. Cần xác minh endpoint thực tế, DNS target, connection string, routing policy, credential scope, replication topology và nơi đặt control plane. Một database được gọi là “regional” vẫn có thể dùng chung storage, KMS hoặc control plane toàn cục.

## 3. Vẽ dependency map và failure domain

Dependency map mô tả dịch vụ nào gọi thành phần nào, qua đường nào và khi thành phần đó lỗi thì ai bị ảnh hưởng. Một bản đồ hữu ích cần thể hiện:

- **Caller và callee:** dịch vụ gọi và dependency được gọi.
- **Region/zone:** caller, dependency và bản sao dự phòng nằm ở đâu.
- **Loại phụ thuộc:** synchronous request, asynchronous event, read/write, control plane hay telemetry.
- **Mức quan trọng:** dependency có nằm trên đường giao dịch cốt lõi không; có thể fallback không.
- **Ownership:** đội sở hữu dịch vụ, đội sở hữu dependency và kênh on-call.
- **Failure behavior:** timeout, retry, cache, queue, failover hoặc fail-closed/fail-open.
- **Shared resource:** endpoint, quota, credential, DNS, KMS, network, storage hoặc control plane nào đang được dùng chung.

Ví dụ một hệ thống nhiều region:

```mermaid
flowchart TB
    subgraph R1[Region A]
      A1[Checkout API A]
      I1[Identity client A]
      A1 --> I1
    end
    subgraph R2[Region B]
      A2[Checkout API B]
      I2[Identity client B]
      A2 --> I2
    end
    I1 --> IDP[Shared Identity Provider]
    I2 --> IDP
    A1 --> PAY[Shared Payment Gateway]
    A2 --> PAY
    A1 --> KMS[Global KMS]
    A2 --> KMS
```

Trong sơ đồ, application được triển khai ở hai region nhưng Identity Provider, Payment Gateway và KMS vẫn là dependency dùng chung. Nếu Identity Provider lỗi, cả hai region có thể không xác thực được request mới; nếu Payment Gateway lỗi, chức năng thanh toán có thể suy giảm trong khi các chức năng khác vẫn hoạt động.

Không chỉ ghi “dependency shared”. Hãy ghi chính xác thành phần nào dùng chung, endpoint nào, credential/quota nào, failure mode nào và service nào đi qua nó. Những chi tiết đó quyết định alert scope và cách điều tra.

## 4. Xác định phạm vi lan truyền (blast radius)

Blast radius là tập hợp dịch vụ, region, workload hoặc người dùng có thể bị ảnh hưởng khi một thành phần lỗi. Đánh giá theo nhiều chiều:

1. **Số caller:** bao nhiêu dịch vụ gọi dependency này?
2. **Phạm vi địa lý:** một zone, một region hay nhiều region?
3. **Độ quan trọng của luồng:** dependency nằm trên đường login, thanh toán, ghi dữ liệu hay chỉ một chức năng phụ?
4. **Mức độ phụ thuộc:** request có thể hoàn tất khi dependency lỗi không, hay bị chặn hoàn toàn?
5. **Khả năng fallback:** cache, queue, degraded mode hoặc phương án thay thế có hoạt động an toàn không?
6. **Tính dùng chung:** quota, account, credential, network path hoặc control plane có cùng một điểm lỗi không?
7. **Thời gian:** tác động xuất hiện tức thì, sau khi cache hết hạn, khi token hết hạn hay khi backlog đầy?

Một dependency có thể không gây lỗi ngay khi mất kết nối. Ví dụ, dịch vụ dùng cached token có thể tiếp tục phục vụ một thời gian; sau đó request mới cần introspection hoặc refresh token sẽ bắt đầu lỗi. Tương tự, broker ngừng nhận message có thể chưa làm API lỗi ngay, nhưng queue backlog và tuổi message tăng dần tới khi vượt SLA.

### Ma trận đánh giá blast radius

| Mức | Phạm vi | Ví dụ | Phản ứng gợi ý |
|---|---|---|---|
| Hẹp | Một workload hoặc một vùng, có phương án thay thế | Một replica cache regional lỗi | Cảnh báo owner vùng, theo dõi capacity và user SLI |
| Trung bình | Một service hoặc nhiều workload trong một region | Regional DNS resolver hoặc database replica suy giảm | Page đội service/platform theo tác động, kiểm tra failover |
| Rộng | Nhiều service hoặc nhiều region cùng dùng dependency | Identity provider hoặc KMS global không khả dụng | Incident chung, page owner dependency và các service bị ảnh hưởng |
| Toàn hệ thống | Dependency nền tảng ảnh hưởng phần lớn traffic hoặc khả năng vận hành | Global network/control plane hoặc account-level quota bị lỗi | P1/major incident theo impact, điều phối nhiều đội và cập nhật liên tục |

Phạm vi rộng không tự động đồng nghĩa P1. Severity vẫn cần dựa trên tác động thực tế, chức năng cốt lõi, thời gian, khả năng workaround và rủi ro dữ liệu. Tuy nhiên, một dependency dùng chung có blast radius lớn cần được cảnh báo sớm vì khả năng lan rộng cao.

## 5. Nhận diện dấu hiệu của lỗi dùng chung

Một dấu hiệu quan trọng là nhiều caller hoặc nhiều region có triệu chứng tương tự trong cùng khoảng thời gian. Ví dụ:

- Login API ở Region A và Region B cùng tăng lỗi token introspection.
- Nhiều service cùng có TLS handshake failure tới một endpoint.
- Các workload ở nhiều region cùng không lấy được secret hoặc không ký được dữ liệu từ KMS.
- Nhiều queue consumer cùng gặp lỗi schema registry hoặc broker.
- Các service không liên quan về nghiệp vụ cùng tăng DNS lookup latency.
- Nhiều region cùng nhận HTTP 429 từ một provider dùng chung.

Tương quan thời gian và triệu chứng là tín hiệu để điều tra, không phải bằng chứng tuyệt đối về root cause. Một đợt deploy chung, lỗi certificate, thay đổi network policy hoặc sự cố telemetry cũng có thể tạo pattern tương tự.

### Dấu hiệu regional hay global?

| Quan sát | Giả thuyết cần kiểm tra |
|---|---|
| Một service lỗi chỉ ở một region, các caller khác bình thường | Regional instance, network path, DNS resolver hoặc deployment của vùng đó |
| Nhiều service trong một region cùng lỗi | Failure domain chung của region: network, DNS, ingress, storage hoặc control plane |
| Cùng một dependency lỗi ở nhiều region, các dependency khác vẫn tốt | Shared endpoint/provider, credential, quota, policy hoặc control plane của dependency |
| Nhiều loại dependency cùng lỗi ở nhiều region | Network backbone, DNS, identity, cloud account hoặc monitoring pipeline dùng chung |
| Service SLI xấu nhưng dependency metrics bình thường | Lỗi ứng dụng, dữ liệu, cấu hình hoặc một dependency chưa được instrument |

Hãy so sánh tín hiệu từ các nguồn độc lập: user-facing synthetic checks, service SLI, dependency client metrics, server-side health và provider status nếu đáng tin cậy.

## 6. Phân biệt lỗi dependency với lỗi của caller

Khi nhiều dịch vụ báo lỗi, cần xác định lỗi nằm ở dependency, client integration hay network path. Những tín hiệu hữu ích:

| Tín hiệu | Có thể chỉ ra | Cần xác minh |
|---|---|---|
| Connection timeout từ nhiều caller | Dependency không nhận kết nối hoặc đường mạng bị nghẽn | Network path, DNS, firewall, endpoint health |
| TLS/certificate error đồng loạt | Certificate hết hạn, chain hoặc trust store thay đổi | Certificate, CA bundle, clock và cấu hình client |
| HTTP 401/403 từ nhiều region | Credential, token, permission hoặc policy chung | Token expiry, issuer, audience, scope và thay đổi quyền |
| HTTP 429 từ provider | Shared quota hoặc rate limit | Quota theo account/key, retry-after, traffic shift |
| HTTP 5xx từ dependency | Dependency hoặc upstream của nó suy giảm | Server-side metrics, request ID, provider incident |
| Một caller lỗi, caller khác vẫn tốt | Client config, connection pool, deployment hoặc request pattern riêng | Phiên bản client, payload, timeout và route của caller |
| DNS lookup lỗi ở nhiều region | Resolver, authoritative DNS hoặc record/policy | Query cụ thể, resolver path, TTL và propagation |

Không chỉ dựa vào mã HTTP. Một HTTP 200 có thể trả kết quả nghiệp vụ sai; một HTTP 503 có thể được phát ra bởi proxy phía caller chứ không phải dependency gốc. Trace, server logs và request correlation giúp phân biệt.

## 7. Tính đến failover và sự cố khuếch đại sau chuyển vùng

Failover có thể giảm tác động của một regional failure nhưng cũng làm tăng tải lên dependency còn lại. Một số failure mode phổ biến:

- **Traffic shift:** Region A mất dịch vụ, traffic chuyển sang Region B và làm B vượt capacity.
- **Shared dependency overload:** cả A và B cùng gọi một database/provider toàn cục; retry và traffic chuyển vùng làm dependency quá tải.
- **Quota concentration:** nhiều region dùng chung API key/account; failover làm quota bị tiêu thụ nhanh.
- **Replication lag:** region dự phòng nhận traffic nhưng dữ liệu chưa đồng bộ tới mức cần thiết.
- **Control-plane dependency:** data plane còn chạy nhưng không thể cập nhật route, secret hoặc policy khi control plane lỗi.
- **Split-brain/dual-write:** hai region cùng nhận ghi khi cơ chế fencing hoặc leader election không đúng.
- **Recovery surge:** khi dependency phục hồi, retry, queue replay và cache refresh đồng loạt tạo đỉnh tải mới.

Không coi failover thành công chỉ vì health check của region dự phòng trả healthy. Cần xác minh end-to-end SLI, capacity, data consistency, queue age và khả năng của các dependency dùng chung.

### Ví dụ: chuyển traffic làm quá tải provider dùng chung

Giả sử hai region đều dùng một Payment Gateway với quota toàn cục. Region A gặp lỗi network và 70% traffic được chuyển sang Region B. Nếu Region B tiếp tục retry mỗi request lỗi, số lần gọi tới Gateway có thể vượt quota, khiến cả hai region cùng bị từ chối. Sự cố ban đầu ở Region A trở thành lỗi thanh toán toàn cầu.

Các biện pháp phòng ngừa:

- Theo dõi quota và request rate ở cấp provider/account, không chỉ theo region.
- Có concurrency limit và retry budget chung hoặc được phân bổ giữa region.
- Không retry đồng loạt sau failover; dùng backoff/jitter và giới hạn replay.
- Kiểm tra capacity region nhận traffic trước khi chuyển toàn bộ.
- Có degraded mode hoặc tạm ngừng chức năng phụ nếu dependency cốt lõi bị giới hạn.
- Cảnh báo khi traffic share, error rate hoặc quota usage thay đổi đột ngột.

## 8. Thiết kế tín hiệu và alert ở cấp dependency

Mỗi dependency quan trọng nên có một bộ tín hiệu thể hiện availability, latency, error, saturation và tính đúng đắn:

- **Availability:** endpoint có thể kết nối và hoàn tất thao tác kiểm tra không?
- **Latency:** p50/p95/p99 theo operation và region ra sao?
- **Errors:** timeout, reset, 4xx/5xx, auth failure, throttling và lỗi TLS.
- **Saturation:** connection, worker, queue, quota, CPU/memory và storage.
- **Correctness:** request có trả kết quả hợp lệ, dữ liệu có nhất quán, transaction có được commit đúng không?
- **Freshness/lag:** replication lag, message age, cache freshness hoặc thời gian cấp token.

Nhãn metric nên có cardinality được kiểm soát, thường gồm `dependency`, `caller_service`, `region`, `environment`, `operation` và `outcome`. Tránh đưa user ID, request ID, token hoặc raw URL vào metric labels.

### Ví dụ: tỷ lệ lỗi gọi dependency theo region

Giả sử client instrumentation phát metric `dependency_requests_total` với labels `dependency`, `caller_service`, `region`, `environment` và `outcome`:

```promql
sum by (dependency, region) (
  rate(dependency_requests_total{
    environment="production",
    outcome="error"
  }[5m])
)
/
sum by (dependency, region) (
  rate(dependency_requests_total{
    environment="production"
  }[5m])
)
```

Biểu thức cho biết tỷ lệ lỗi theo dependency và region. Trong production cần thêm điều kiện số request tối thiểu, xử lý mẫu số bằng 0, tách lỗi retryable và non-retryable, đồng thời có alert riêng cho telemetry missing. Tên metric/labels là ví dụ, cần khớp instrumentation thật.

### Ví dụ: phát hiện nhiều region cùng lỗi một dependency

Có thể tạo recording rule hoặc dashboard để đếm số region có error ratio vượt ngưỡng. Ví dụ khái niệm:

```promql
count by (dependency) (
  (
    sum by (dependency, region) (
      rate(dependency_requests_total{outcome="error"}[5m])
    )
    /
    sum by (dependency, region) (
      rate(dependency_requests_total[5m])
    )
  ) > 0.10
) >= 2
```

Điều kiện `>= 2` là ví dụ để nhận diện từ hai region trở lên cùng có tỷ lệ lỗi cao. Không dùng điều kiện này làm bằng chứng duy nhất để tự động kết luận dependency global đã hỏng: cần số mẫu tối thiểu, kiểm tra vùng có traffic, loại trừ no-data và so sánh với server-side health.

## 9. Kết hợp dependency alert với service SLI

Dependency alert trả lời “thành phần nào đang suy giảm”; service alert trả lời “người dùng có bị ảnh hưởng không”. Cần giữ cả hai lớp:

| Dependency signal | Service signal | Cách diễn giải |
|---|---|---|
| Dependency lỗi, service SLI bình thường | Bình thường | Có thể đang được cache/fallback che chắn; cảnh báo owner dependency ở mức phù hợp và theo dõi headroom |
| Dependency lỗi, một service SLI xấu | Một service bị ảnh hưởng | Page service owner và dependency owner, liên kết cùng incident nếu có bằng chứng |
| Dependency lỗi ở nhiều region, nhiều service SLI xấu | Tác động rộng | Nghi ngờ shared failure; mở incident chung và điều phối nhiều đội |
| Dependency metrics bình thường, service SLI xấu | Một service hoặc một luồng lỗi | Điều tra application, cấu hình, dữ liệu hoặc dependency chưa được instrument |
| Dependency telemetry mất, service SLI bình thường | Chưa rõ trạng thái dependency | Cảnh báo observability riêng; không kết luận dependency healthy |

Đừng inhibit mọi service alert chỉ vì shared dependency alert đang firing. Service alerts cung cấp bằng chứng tác động tới người dùng và có thể cho thấy mức độ khác nhau giữa các region. Nếu cần giảm notification, group theo dependency/incident hoặc dùng inhibition chỉ cho alert phụ thực sự là triệu chứng trùng; giữ page service-level khi SLO vi phạm.

## 10. Correlation và grouping khi nhiều region cùng bị ảnh hưởng

Khi một shared dependency lỗi, có thể xuất hiện nhiều alert tương tự từ từng region và caller. Hãy chọn group key phản ánh thành phần dùng chung nhưng vẫn giữ chiều thông tin cần cho điều tra.

Ví dụ:

- Group dependency alerts theo `alertname`, `dependency`, `environment` để tạo một incident chung.
- Giữ `region` trong nội dung notification hoặc danh sách alert để biết vùng nào bị ảnh hưởng.
- Group service impact theo `service`, `region`, `environment` để không che mất khác biệt về tác động giữa vùng.
- Nếu từng region có owner trực riêng, route theo `region` hoặc team tương ứng nhưng liên kết về incident chung.

Không bỏ `region` khỏi mọi nơi chỉ để giảm page. Nếu Region B vẫn khỏe trong khi Region A lỗi, thông tin đó rất quan trọng để xác định failure domain và quyết định failover. Ngược lại, không tạo một page cho mỗi pod/caller khi tất cả cùng phản ánh một shared provider outage.

### Ví dụ inhibition có điều kiện

Nếu đã xác nhận `SharedIdentityProviderUnavailable` là nguyên nhân của các lỗi introspection ở nhiều service, có thể ức chế alert phụ trùng theo cùng environment và provider:

```yaml
inhibit_rules:
- source_matchers:
  - alertname="SharedIdentityProviderUnavailable"
  target_matchers:
  - alertname="IdentityIntrospectionErrors"
  equal: [environment, provider]
```

Đây chỉ là ví dụ về quan hệ source/target. Không inhibit service-level SLO alerts nếu chúng cần page riêng để phản ánh user impact. Alertmanager inhibition chỉ chặn notification theo điều kiện; nó không xóa alert hoặc thay thế việc điều tra từng service.

## 11. Runbook khi nghi ngờ shared dependency failure

Một runbook tốt giúp người trực xác định phạm vi trước khi chuyển traffic hoặc thực hiện failover:

1. **Xác nhận triệu chứng:** service nào lỗi, region nào, thời điểm bắt đầu và SLI/SLO nào bị ảnh hưởng?
2. **So sánh giữa region:** cùng dependency có lỗi ở nhiều vùng không? Có vùng nào còn khỏe để làm đối chứng?
3. **Kiểm tra topology:** caller dùng endpoint, DNS, credential, quota và control plane nào? Có thành phần global dùng chung không?
4. **Kiểm tra dependency:** availability, latency, error code, saturation, quota, provider status và server-side telemetry.
5. **Tìm thay đổi gần đây:** deploy, DNS record, certificate rotation, IAM policy, secret, firewall, routing hoặc quota change.
6. **Đánh giá blast radius:** liệt kê service/region/luồng người dùng bị ảnh hưởng và các service có nguy cơ tiếp theo.
7. **Chọn mitigation:** rate limit, giảm retry, circuit breaker, chuyển vùng, dùng fallback hoặc tạm dừng chức năng phụ theo runbook.
8. **Xác minh an toàn:** capacity vùng nhận, data consistency, replication lag, queue backlog, idempotency và khả năng rollback.
9. **Cập nhật incident:** owner dependency, service owners, IC, người dùng bị ảnh hưởng, hành động và thời điểm cập nhật tiếp theo.
10. **Xác minh phục hồi:** kiểm tra end-to-end synthetic, user SLI ở từng region và trạng thái dependency trước khi resolve.

Không chuyển traffic chỉ vì một dependency alert firing. Nếu vùng dự phòng dùng cùng dependency, failover có thể không giúp ích và thậm chí làm tăng tải. Hãy xác minh độc lập trước khi thay đổi routing.

## 12. Ví dụ: Identity provider dùng chung lỗi ở hai region

Giả sử Checkout và Admin API tại Region A và Region B cùng gọi một Identity Provider toàn cục để introspect token. Trong vài phút, các request introspection tăng timeout và 5xx:

| Quan sát | Region A | Region B | Ý nghĩa |
|---|---|---|---|
| Identity request timeout | Tăng mạnh | Tăng mạnh | Có khả năng lỗi nằm ở dependency hoặc đường dùng chung |
| Checkout 5xx | Tăng | Tăng nhẹ | Tác động khác nhau do cache và traffic profile |
| Admin API auth failure | Tăng | Tăng | Một luồng khác cũng phụ thuộc Identity Provider |
| DNS lookup | Bình thường | Bình thường | Ít bằng chứng cho lỗi DNS resolver |
| Synthetic login | Thất bại | Thất bại | Xác nhận tác động end-to-end ở cả hai region |

Quy trình phản ứng:

- Mở incident chung cho shared Identity Provider và page owner của dependency.
- Page Checkout/Admin service owners theo SLI thực tế; ghi rõ mức ảnh hưởng từng region.
- Kiểm tra provider status, server-side errors, credential, certificate và quota.
- Dùng cache token hiện có chỉ trong thời hạn và chính sách an toàn; không bỏ qua xác thực hoặc mở quyền quá mức.
- Giảm retry và áp dụng circuit breaker nếu dependency quá tải.
- Không chuyển toàn bộ traffic sang Region B vì B dùng cùng provider.
- Khi provider phục hồi, mở lại traffic theo từng bước và xác minh login, token refresh, audit và service SLI ở cả hai region.

Ví dụ cho thấy một shared dependency có thể gây tác động khác nhau giữa các service và region. Alert nên thể hiện cả nguyên nhân nghi ngờ lẫn từng user journey bị ảnh hưởng.

## 13. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Cho rằng multi-region đồng nghĩa độc lập hoàn toàn | Bỏ sót DNS, KMS, identity hoặc control plane dùng chung | Vẽ dependency map theo endpoint và failure domain thực tế |
| Chỉ có alert theo region, không có góc nhìn dependency | Không nhận ra nhiều region cùng lỗi một provider | Theo dõi dependency metrics có nhãn caller và region |
| Chỉ page dependency, không đo service impact | Không biết chức năng nào và người dùng nào bị ảnh hưởng | Kết hợp dependency health với service SLI/SLO |
| Inhibit toàn bộ service alerts khi dependency lỗi | Che mất khác biệt và mức độ user impact | Giữ service-level page; chỉ inhibit triệu chứng phụ trùng |
| Failover sang vùng dùng cùng provider | Tăng tải nhưng không loại bỏ failure domain | Kiểm tra dependency chung trước khi chuyển traffic |
| Retry không giới hạn khi provider lỗi | Khuếch đại lưu lượng và làm lỗi lan rộng | Retry budget, backoff/jitter, timeout và circuit breaker |
| Group bỏ mất region | Không biết vùng nào còn khỏe hoặc cần bảo vệ | Giữ region trong payload hoặc group phù hợp |
| Coi telemetry missing là dependency healthy | Mất khả năng phát hiện lỗi | Alert no-data và kiểm tra độc lập |
| Không cập nhật owner dependency | Incident bị chuyển vòng giữa các đội | Gắn owner, receiver, runbook và fallback trong metadata |

## 14. Checklist xây dựng cảnh báo cho shared dependency

Trước khi đưa vào production:

- [ ] Có dependency map thể hiện caller, callee, region, endpoint và owner.
- [ ] Đã phân biệt dependency global, regional, replicated và control-plane shared.
- [ ] Đã xác định failure domain, blast radius và luồng người dùng phụ thuộc.
- [ ] Có metric availability, latency, error, saturation và correctness phù hợp.
- [ ] Metric phân biệt caller, dependency và region mà không tạo cardinality quá lớn.
- [ ] Có user-facing SLI/SLO alerts ở từng region quan trọng.
- [ ] Có logic nhận diện nhiều region cùng lỗi nhưng không coi correlation là root cause chắc chắn.
- [ ] Có no-data/telemetry alerts và synthetic checks độc lập.
- [ ] Grouping/inhibition giảm notification trùng mà vẫn giữ service impact alerts.
- [ ] Route tới dependency owner và service owners; có fallback và incident commander.
- [ ] Runbook xem xét shared quota, credential, DNS, KMS, control plane và network.
- [ ] Failover được kiểm thử với capacity, consistency, replication lag và retry amplification.
- [ ] Có quy trình xác minh phục hồi theo từng region trước khi resolve incident.

## 15. Kiểm thử và diễn tập phạm vi lan truyền

Thực hiện trong staging hoặc theo kế hoạch chaos engineering được phê duyệt:

1. Làm một regional dependency endpoint chậm và xác nhận chỉ vùng liên quan bị cảnh báo nếu topology thật sự tách biệt.
2. Làm shared provider lỗi trong môi trường thử nghiệm và xác nhận các caller/region liên quan cùng được nhận diện.
3. Mô phỏng DNS, certificate hoặc credential lỗi để kiểm tra nhiều dependency client có triệu chứng tương quan.
4. Thử failover traffic và quan sát capacity, quota, retry ratio, queue và SLI ở vùng nhận.
5. Tắt một nguồn telemetry để xác nhận hệ thống báo no-data thay vì kết luận dependency khỏe.
6. Kiểm tra grouping/inhibition: alert phụ được gom đúng nhưng page user impact vẫn được gửi.
7. Khôi phục dependency và xác minh traffic tăng dần, backlog xử lý an toàn, SLI ổn định ở mọi region.

Mỗi thử nghiệm cần có phạm vi, người giám sát, tiêu chí dừng và phương án rollback. Không gây lỗi cho provider production hoặc chuyển traffic thật nếu chưa có phê duyệt và kế hoạch phục hồi.

## 16. Đo chất lượng phát hiện shared dependency

Theo dõi các chỉ số sau để cải thiện thiết kế:

- **Time to identify shared cause:** thời gian từ triệu chứng đầu tiên tới khi xác định dependency dùng chung có khả năng liên quan.
- **Blast-radius accuracy:** mức độ khớp giữa service/region được dự báo và phạm vi thực tế sau incident.
- **Cross-region detection delay:** thời gian phát hiện cùng một dependency có lỗi ở nhiều region.
- **Dependency-to-user impact correlation:** khả năng liên hệ dependency errors với service SLI và business outcome.
- **Misrouted/unowned dependency alerts:** số cảnh báo không có owner hoặc đi sai đội.
- **Failover amplification:** mức tăng request, retry, quota usage và queue sau khi chuyển traffic.
- **No-data detection:** thời gian phát hiện khi telemetry của dependency bị mất.
- **Duplicate notification rate:** số page trùng cho cùng một shared incident.

Nếu thời gian xác định nguyên nhân chung cao, bổ sung dependency metadata và dashboard so sánh region. Nếu blast radius dự báo sai, cập nhật topology và owner map. Nếu failover làm sự cố nặng hơn, xem lại shared quota, dependency placement, retry policy và capacity planning.

Nhận diện shared dependency giúp đội vận hành nhìn xuyên qua ranh giới region và service. Khi dependency map phản ánh đúng failure domain, cảnh báo kết hợp được sức khỏe thành phần với tác động người dùng, và runbook kiểm tra cả failover lẫn khuếch đại tải, đội trực có thể phát hiện sớm sự cố lan truyền và chọn biện pháp giảm thiểu an toàn hơn.
