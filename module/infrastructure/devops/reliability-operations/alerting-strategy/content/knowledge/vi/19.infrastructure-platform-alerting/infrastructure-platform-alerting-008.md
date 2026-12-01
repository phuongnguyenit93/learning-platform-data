# Theo dõi chứng chỉ, tên miền và thông tin xác thực sắp hết hạn

Chứng chỉ TLS, tên miền và thông tin xác thực thường hoạt động âm thầm cho tới khi hết hạn hoặc bị thu hồi. Khi đó, API có thể mất kết nối HTTPS, người dùng không truy cập được website, service không gọi được dependency, pipeline không deploy được hoặc workload không còn quyền truy cập cloud. Đây là nhóm rủi ro có thể dự báo trước: ngày hết hạn thường đã biết, nhưng cảnh báo chỉ hữu ích nếu phát hiện đúng tài sản, đúng người sở hữu và đủ sớm để gia hạn, triển khai hoặc xoay vòng an toàn.

Trong DEVOPS_ALERTING_STRATEGY, cảnh báo hạ tầng cần phản ánh sức khỏe dịch vụ và khả năng tiếp tục phục vụ người dùng. Theo dõi expiry vì vậy không dừng ở việc đọc trường `notAfter` hoặc ngày hết hạn đăng ký. Cần duy trì inventory có owner, kiểm tra trạng thái thực tế ở endpoint và provider, theo dõi cả quy trình gia hạn/rotation, phân biệt cảnh báo sớm với sự cố khẩn cấp, và xác minh sau thay đổi rằng hệ thống thật sự dùng chứng chỉ hoặc credential mới.

## 1. Ba nhóm tài sản và ba kiểu hết hạn

Ba nhóm tài sản có cơ chế quản lý khác nhau:

| Nhóm | Ví dụ | Điều gì hết hạn? | Hậu quả có thể xảy ra |
|---|---|---|---|
| Chứng chỉ | TLS server/client certificate, mTLS certificate, signing certificate | Khoảng hiệu lực của chứng chỉ, thường được xác định bởi `notBefore` và `notAfter` | TLS handshake bị từ chối, client không tin cậy server, service-to-service auth lỗi, chữ ký không còn hợp lệ |
| Tên miền | `example.com`, subdomain đăng ký riêng, domain dùng cho API hoặc website | Quyền đăng ký/renew domain tại registrar hoặc registry | Domain có thể ngừng phân giải, bị giữ, bị xóa hoặc bị người khác đăng ký lại sau quy trình hết hạn |
| Thông tin xác thực | API key, OAuth client secret, cloud access key, service account key, SSH key/certificate, database credential | Thời hạn do hệ thống cấp phát hoặc chính sách nội bộ quy định; một số key không có expiry tự động | Request bị từ chối, workload mất quyền, pipeline hoặc integration dừng hoạt động, hoặc credential cũ tiếp tục tồn tại quá lâu |

Không nhầm ngày hết hạn domain với DNS TTL. TTL là thời gian resolver cache một bản ghi DNS; nó không phải thời điểm domain registration hết hạn. Tương tự, chứng chỉ TLS hết hạn khác với việc private key bị lộ hoặc chứng chỉ bị thu hồi trước ngày hết hạn. Mỗi loại rủi ro cần tín hiệu và runbook riêng.

## 2. Xây dựng inventory có owner và nguồn dữ liệu đáng tin cậy

Không thể cảnh báo tốt nếu không biết đang sở hữu những chứng chỉ, domain và credential nào. Inventory nên là danh mục metadata, có thể lấy từ certificate manager, cloud secret manager, registrar, DNS inventory, CMDB, service catalog, deployment platform và hệ thống IAM.

Các trường nên có:

| Trường | Ý nghĩa |
|---|---|
| `asset_id` | ID ổn định, không chứa bí mật |
| `asset_type` | `tls_certificate`, `domain`, `api_credential`, `oauth_client_secret`, `cloud_key`... |
| `asset_ref` | Tham chiếu tới object trong hệ thống quản lý, không phải secret value |
| `service` / `environment` | Dịch vụ và môi trường sử dụng |
| `owner_team` / `owner_contact` | Đội chịu trách nhiệm gia hạn hoặc rotation |
| `not_after` / `expires_at` | Thời điểm hết hạn theo UTC nếu tài sản có expiry |
| `issuer` / `provider` / `registrar` | Nguồn cấp hoặc nhà cung cấp |
| `endpoint` / `hostname` / `consumer` | Nơi tài sản đang được sử dụng |
| `renewal_method` | ACME, cert-manager, registrar auto-renew, secret manager rotation hoặc thủ công |
| `renewal_status` | Enabled, pending, failed, unknown... theo nguồn |
| `last_verified_at` | Lần cuối xác minh trạng thái thực tế |
| `rotation_window` | Khoảng thời gian cần để triển khai và chuyển đổi |
| `criticality` | Mức độ quan trọng của service hoặc dependency |

Inventory cần có quy trình phát hiện tài sản mới, thay đổi owner và loại bỏ tài sản đã ngừng sử dụng. Một bản ghi không có owner không thể trở thành cảnh báo có hành động. Khi không xác định được owner, route tới nhóm platform/asset-governance để phân loại và gán trách nhiệm; không gửi vào một mailbox chung không ai theo dõi.

### Chọn nguồn dữ liệu theo loại tài sản

- Chứng chỉ đang được trình bày ở endpoint: kiểm tra TLS handshake từ bên ngoài hoặc từ các network zone quan trọng.
- Chứng chỉ trong secret store: đọc metadata expiry từ certificate manager hoặc secret manager; không đọc private key để tạo metric.
- Domain: lấy ngày hết hạn và trạng thái auto-renew từ registrar/registry qua API được hỗ trợ; RDAP/WHOIS có thể bổ sung dữ liệu nhưng không phải nguồn vận hành duy nhất.
- Credential: đọc metadata từ IAM/secret manager, gồm expiry, trạng thái active, rotation policy và last-used nếu provider hỗ trợ.
- Workload đang dùng credential: kiểm tra kết quả xác thực hoặc trạng thái rotation ở chính consumer để biết credential mới đã được áp dụng thật chưa.

Không suy ra rằng tài sản đã được gia hạn chỉ vì một bản ghi inventory có ngày mới. Cần xác minh provider đã cấp mới, endpoint đã cài mới và consumer đã sử dụng thành công.

## 3. Theo dõi chứng chỉ TLS

Một chứng chỉ X.509 có khoảng hiệu lực, thường gồm `notBefore` và `notAfter`. Với TLS server, client kiểm tra chuỗi tin cậy, hostname/SAN, thời hạn, thuật toán và các chính sách xác thực khác. Hết hạn là một nguyên nhân phổ biến nhưng không phải lỗi duy nhất.

Các điểm cần theo dõi:

- Ngày hết hạn `notAfter` của chứng chỉ đang được endpoint trình bày.
- Ngày hết hạn của intermediate certificate và các thành phần chain liên quan.
- Hostname có khớp SAN hay không; chứng chỉ có đúng endpoint/virtual host không.
- Chain có nối tới trust anchor mà client sử dụng không.
- Issuer, serial number, fingerprint và thời điểm phát hành để nhận biết cert đã đổi.
- Trạng thái cấp mới, deploy, reload/restart và xác minh sau renew.
- Endpoint có nhiều replica/region hay không; một node cũ có thể vẫn trình bày chứng chỉ sắp hết hạn.

Không chỉ đọc chứng chỉ trong secret store. Hãy probe endpoint từ các network path đại diện cho client thật. Một cert mới có thể đã được cấp nhưng chưa được gắn vào ingress, load balancer, API gateway hoặc pod; ngược lại, endpoint đã đổi cert nhưng inventory chưa cập nhật.

### Phân biệt expiry với lỗi TLS khác

TLS handshake có thể thất bại do hostname mismatch, chain thiếu intermediate, CA không được tin cậy, đồng hồ hệ thống sai, protocol/cipher không tương thích hoặc chứng chỉ bị thu hồi. Alert `certificate expires soon` không phát hiện tất cả các lỗi này. Cần có probe xác thực TLS thành công và cảnh báo riêng cho `probe_success` hoặc lỗi handshake.

## 4. Kiểm tra TLS endpoint bằng Blackbox Exporter

Prometheus Blackbox Exporter có thể probe HTTPS endpoint và cung cấp metric về chứng chỉ TLS, trong đó `probe_ssl_earliest_cert_expiry` biểu diễn thời điểm hết hạn sớm nhất trong chuỗi chứng chỉ được probe theo dạng Unix timestamp.

Ví dụ cấu hình scrape:

```yaml
scrape_configs:
  - job_name: blackbox-https
    metrics_path: /probe
    params:
      module: [http_2xx]
    static_configs:
      - targets:
          - https://api.example.com/health
          - https://www.example.com/
    relabel_configs:
      - source_labels: [__address__]
        target_label: __param_target
      - source_labels: [__param_target]
        target_label: instance
      - target_label: __address__
        replacement: blackbox-exporter.monitoring.svc:9115
```

Đây là ví dụ cấu trúc; cần khai báo module Blackbox phù hợp và kiểm tra TLS validation, timeout, redirect, DNS và network route theo môi trường thực tế. Không để endpoint thử nghiệm hoặc URL không thuộc quyền quản lý lọt vào danh sách production.

### Tính thời gian còn lại

Vì `probe_ssl_earliest_cert_expiry` là Unix timestamp tính bằng giây, có thể tính số giây còn lại bằng:

```promql
probe_ssl_earliest_cert_expiry - time()
```

Ví dụ cảnh báo còn dưới 30 ngày:

```promql
(
  probe_ssl_earliest_cert_expiry - time()
) < 30 * 24 * 60 * 60
```

Và cảnh báo endpoint không probe thành công:

```promql
probe_success == 0
```

Trong thực tế, cần lọc theo job/môi trường và thêm `for` để tránh dao động ngắn. Cảnh báo thiếu metric cũng phải được xử lý; biểu thức so sánh không tự phát ra alert khi series biến mất. Có thể dùng `absent()` hoặc một rule inventory/scrape health riêng để phát hiện target không còn được scrape.

## 5. Domain registration và DNS là hai lớp khác nhau

Domain registration được quản lý bởi registrar và registry. DNS zone chứa bản ghi A/AAAA, CNAME, MX, TXT, NS và các bản ghi khác. Domain hết hạn có thể ảnh hưởng quyền kiểm soát tên miền; DNS sai cấu hình có thể làm dịch vụ không phân giải được dù domain vẫn còn hạn.

Theo dõi tối thiểu:

- Registration expiry date và trạng thái domain tại registrar.
- Auto-renew đã bật chưa; payment method/billing có vấn đề không.
- Registrar account và email liên hệ có còn truy cập được không.
- Domain có trạng thái hold, pending delete, redemption hoặc trạng thái hạn chế khác không.
- Nameserver delegation có đúng không; DNSSEC/DS record có hợp lệ không nếu dùng.
- Các record quan trọng có phân giải đúng từ resolver và khu vực cần hỗ trợ không.
- Domain có được dùng trong certificate SAN, OAuth redirect URI, webhook callback hoặc email routing không.

### Kiểm tra DNS độc lập

Một probe DNS nên xác minh cả câu trả lời và loại record mong đợi. Ví dụ:

```bash
dig +noall +answer api.example.com A
dig +noall +answer example.com NS
dig +noall +answer example.com MX
```

Các lệnh chỉ minh họa truy vấn; kết quả cần được so với cấu hình mong đợi và kiểm tra từ nhiều resolver/region khi phù hợp. Một câu trả lời DNS tồn tại không chứng minh domain registration còn hạn hoặc traffic đi tới endpoint khỏe.

RDAP/WHOIS có thể có cache, giới hạn truy vấn hoặc khác biệt theo registry. Tốt nhất lấy expiry và auto-renew từ registrar account/API mà tổ chức sở hữu, sau đó đối chiếu với dữ liệu registry khi cần. Cần cảnh báo lỗi API/không lấy được dữ liệu vì trạng thái `unknown` không đồng nghĩa domain còn hạn.

## 6. Theo dõi thông tin xác thực và secret expiry

Credential có nhiều dạng và vòng đời khác nhau:

- API key của service hoặc nhà cung cấp.
- OAuth client secret và signing key.
- Cloud access key/service account key.
- Database password, broker credential và service-to-service token.
- SSH key, SSH certificate và client mTLS certificate.
- Token hoặc credential dùng trong CI/CD, backup, monitoring và automation.

Không phải credential nào cũng có expiry được provider thực thi. Với key không có ngày hết hạn, inventory vẫn cần `rotation_due_at` hoặc `last_rotated_at` theo chính sách nội bộ. Không ghi secret value vào Prometheus label, log, annotation, dashboard hoặc ticket. Chỉ xuất metadata an toàn như opaque reference, owner, loại credential, expiry timestamp và trạng thái rotation.

### Theo dõi cả provider và consumer

Một credential có thể đã được tạo mới trong secret manager nhưng workload vẫn dùng bản cũ do chưa reload, cache hoặc deploy. Cần kiểm tra:

- Metadata expiry và trạng thái active/disabled/revoked ở provider.
- Secret version mới đã được tạo và phân phối chưa.
- Các consumer đã nhận version mới chưa; có consumer cũ vẫn còn hoạt động không.
- Authentication success/error của từng consumer sau rotation.
- Credential cũ đã bị revoke sau khi xác nhận chuyển đổi chưa.
- Last-used timestamp hoặc audit event có cho thấy key cũ vẫn được sử dụng không.

Không revoke key cũ ngay khi vừa tạo key mới nếu consumer chưa chuyển đổi. Ngược lại, cũng không để hai key cùng hoạt động vô thời hạn chỉ vì ngại hoàn tất rotation.

## 7. Quy trình gia hạn và rotation an toàn

Gia hạn certificate, domain và credential đều cần kế hoạch trước expiry, nhưng trình tự kỹ thuật khác nhau.

### Certificate renewal

1. Xác nhận issuer, SAN, key usage, chain, endpoint và owner.
2. Kiểm tra ACME/cert-manager hoặc quy trình cấp phát có đủ quyền và quota.
3. Yêu cầu certificate mới với SAN và thời hạn phù hợp.
4. Triển khai cert/key tới secret store, ingress, load balancer hoặc service theo cơ chế an toàn.
5. Reload/restart thành phần cần thiết và xác minh endpoint trình bày serial/fingerprint mới.
6. Probe TLS từ các network path đại diện, kiểm tra chain và hostname.
7. Xác nhận mọi replica/region đã đổi; loại bỏ cert cũ theo policy.

### Domain renewal

1. Xác nhận registrar, registrant account, billing owner và ngày hết hạn.
2. Kiểm tra auto-renew, payment method và email liên hệ.
3. Gia hạn trước thời điểm hết hạn; không chờ trạng thái redemption/hold.
4. Xác minh registrar hiển thị ngày expiry mới và trạng thái domain bình thường.
5. Kiểm tra nameserver, DNSSEC và phân giải các record quan trọng.
6. Kiểm tra các certificate, redirect URI và integration phụ thuộc domain.

### Credential rotation

1. Xác định toàn bộ consumer, quyền hiện tại và owner.
2. Tạo credential mới với quyền tối thiểu, lưu trong secret manager.
3. Cập nhật consumer theo chiến lược overlap; nếu provider hỗ trợ hai key cùng lúc, giữ key cũ trong thời gian chuyển đổi ngắn đã định nghĩa.
4. Kiểm tra authentication và chức năng nghiệp vụ ở từng consumer.
5. Chuyển traffic/workload hoàn toàn sang credential mới.
6. Revoke credential cũ, xác nhận không còn consumer dùng nó và lưu audit.

Nếu provider không hỗ trợ overlap, cần lịch bảo trì hoặc quy trình cutover có rollback được thiết kế riêng. Không tự động revoke trước khi xác nhận khả năng sử dụng của credential mới.

## 8. Đặt lead time theo thời gian cần để xử lý

Một cảnh báo chỉ còn một ngày trước expiry có thể đã quá muộn nếu cần approval, procurement, DNS propagation, phát hành certificate hoặc phối hợp nhiều consumer. Hãy tính lead time theo công việc thực tế:

\[
\text{Required lead time} = \text{approval} + \text{issuance/renewal} + \text{deployment} + \text{verification} + \text{buffer}
\]

Ví dụ chính sách khởi điểm:

| Thời gian còn lại | Hành động gợi ý | Route |
|---|---|---|
| 90 ngày | Xác nhận owner, renewal method và kế hoạch; kiểm tra auto-renew | Ticket planning |
| 60 ngày | Nếu chưa có renewal job hoặc approval, tạo công việc ưu tiên | Owner team |
| 30 ngày | Chưa có bằng chứng gia hạn/rotation thành công thì cảnh báo ưu tiên cao | Service owner/platform |
| 14 ngày | Chưa có kế hoạch triển khai được xác nhận hoặc renewal thất bại | Page/urgent ticket theo criticality |
| 7 ngày | Cần xử lý khẩn cấp, theo dõi hàng ngày và chuẩn bị fallback | On-call/platform owner |
| 72 giờ hoặc đã hết hạn | Xử lý như rủi ro tức thời hoặc sự cố nếu service bị ảnh hưởng | Page theo impact |

Đây là ngưỡng minh họa. Một certificate tự động renew với quy trình đã kiểm chứng có thể dùng lead time khác domain phải gia hạn thủ công. Credential cho hệ thống thanh toán hoặc production control plane có thể cần lead time dài hơn key dùng trong môi trường thử nghiệm.

Không page mọi tài sản ở mốc 90 ngày. Mục tiêu là tạo ticket đủ sớm để hoàn thành công việc, rồi tăng urgency khi không có tiến triển, renewal thất bại hoặc thời gian còn lại nhỏ hơn lead time cần thiết.

## 9. Theo dõi trạng thái auto-renew và job rotation

Ngày expiry không đủ để biết gia hạn có diễn ra hay không. Theo dõi các bước của automation:

- Renewal/rotation job có được schedule và chạy đúng lịch không?
- Job có lỗi do permission, quota, ACME challenge, DNS, provider API hoặc billing không?
- Certificate/credential mới có được tạo không?
- Secret version mới có được phân phối tới mọi consumer không?
- Endpoint/consumer có xác nhận đã sử dụng phiên bản mới không?
- Credential/certificate cũ có được thu hồi hoặc dọn theo policy không?
- Alert có được resolve sau khi kiểm tra thực tế thành công không?

Tạo metric cho lần chạy gần nhất, lần thành công gần nhất, số lần thất bại liên tiếp, thời gian tới lần retry tiếp theo và trạng thái rollout. Không coi một job exit code 0 là bằng chứng end-to-end nếu bước deploy hoặc reload có thể thất bại sau đó.

### Không để monitoring im lặng khi inventory mất dữ liệu

Nếu exporter ngừng hoạt động, metric expiry có thể biến mất và alert `< 30 days` không còn series để đánh giá. Hãy có alert riêng cho scrape failure, exporter health, inventory freshness và số lượng tài sản được quan sát. Một hệ thống không còn nhìn thấy certificate không thể kết luận certificate an toàn.

## 10. Ví dụ metric và Prometheus alert rule

Với certificate endpoint, có thể dùng `probe_ssl_earliest_cert_expiry`. Với domain và credential, một exporter nội bộ có thể phát timestamp metadata từ registrar/secret manager mà không xuất giá trị bí mật.

Ví dụ metric tùy chỉnh:

```text
platform_domain_expiry_timestamp_seconds{
  domain="example.com",
  owner_team="platform",
  environment="production"
} 1798761600

platform_credential_expiry_timestamp_seconds{
  credential_ref="payments-api-key-primary",
  owner_team="payments",
  environment="production"
} 1796173200
```

Các label phải là metadata không nhạy cảm và được kiểm soát cardinality. Không đưa key, token, secret content, email cá nhân hoặc dữ liệu xác thực vào metric. Timestamp là ví dụ minh họa; metric thực tế phải lấy từ nguồn authoritative và ghi rõ đơn vị giây.

Ví dụ rule cảnh báo certificate còn dưới 30 ngày:

```yaml
groups:
  - name: certificate-expiry
    rules:
      - alert: TLSCertificateExpiresSoon
        expr: (probe_ssl_earliest_cert_expiry - time()) < 30 * 24 * 3600
        for: 15m
        labels:
          severity: warning
          urgency: normal
          team: platform
        annotations:
          summary: "TLS certificate sắp hết hạn: {{ $labels.instance }}"
          description: "Chứng chỉ còn dưới 30 ngày. Xác minh owner, chain và trạng thái renewal."
          runbook_url: "https://runbooks.example/certificate-renewal"

      - alert: TLSCertificateExpiresCriticalSoon
        expr: (probe_ssl_earliest_cert_expiry - time()) < 7 * 24 * 3600
        for: 10m
        labels:
          severity: critical
          urgency: high
          team: platform
        annotations:
          summary: "TLS certificate còn dưới 7 ngày: {{ $labels.instance }}"
          description: "Xác minh ngay việc cấp mới, triển khai và probe endpoint."
          runbook_url: "https://runbooks.example/certificate-renewal"
```

Ví dụ metric domain/credential:

```yaml
      - alert: DomainRegistrationExpiresSoon
        expr: (platform_domain_expiry_timestamp_seconds - time()) < 30 * 24 * 3600
        for: 1h
        labels:
          severity: warning
          urgency: normal
          team: platform
        annotations:
          summary: "Domain sắp hết hạn: {{ $labels.domain }}"
          description: "Kiểm tra registrar, auto-renew, billing và DNS delegation."

      - alert: ProductionCredentialExpiresSoon
        expr: (platform_credential_expiry_timestamp_seconds{environment="production"} - time()) < 14 * 24 * 3600
        for: 30m
        labels:
          severity: warning
          urgency: high
          team: platform
        annotations:
          summary: "Credential production sắp hết hạn"
          description: "Kiểm tra consumer, kế hoạch rotation và xác minh sau cutover."
```

Các rule là ví dụ cấu trúc, không phải ngưỡng chung cho mọi tổ chức. Cần bảo đảm timestamp được phát từ nguồn đáng tin cậy, metric không chứa secret, owner label được route đúng và có alert cho dữ liệu mất/không cập nhật. Với nhiều mốc lead time, tránh tạo nhiều page độc lập cho cùng một tài sản; có thể tạo ticket ở mốc xa và chỉ page khi hạn gần hoặc quy trình renewal thất bại.

## 11. Phân biệt expiry warning với lỗi xác thực đang xảy ra

Hai nhóm cảnh báo cần được định tuyến khác nhau:

| Tình huống | Ý nghĩa | Phản ứng |
|---|---|---|
| Certificate còn 60 ngày, auto-renew chưa bật | Rủi ro có thể xử lý trước | Ticket cho owner |
| Certificate còn 14 ngày, renewal job liên tục thất bại | Nguy cơ cao, cần can thiệp sớm | Page/urgent ticket theo criticality và lead time |
| TLS probe thất bại do cert hết hạn | Tác động đang xảy ra ở endpoint | Page đội sở hữu service/platform |
| Domain còn 30 ngày, auto-renew đã xác nhận và registrar billing tốt | Rủi ro đang được kiểm soát nhưng cần xác minh | Ticket theo dõi, không page lặp |
| Domain vào redemption/hold hoặc DNS delegation lỗi | Có nguy cơ mất phân giải/kiểm soát domain | Page theo phạm vi dịch vụ bị ảnh hưởng |
| Credential còn 7 ngày, consumer đã chuyển sang key mới và key cũ chưa revoke | Rotation chưa hoàn tất | Ticket ưu tiên và nhắc owner hoàn tất revoke |
| Credential bị revoke bất ngờ, auth failures tăng | Sự cố đang xảy ra | Page đội service/IAM sở hữu |

Expiry sắp tới thường là công việc có kế hoạch; lỗi handshake hoặc authentication đang ảnh hưởng người dùng là sự cố. Không dùng một severity cho cả hai chỉ vì cùng liên quan tới certificate hoặc credential.

## 12. Kiểm tra tính đúng của inventory và tránh cảnh báo giả

Các nguồn dữ liệu có thể sai hoặc không còn đại diện cho tài sản đang chạy. Hãy kiểm tra:

- Domain có đúng registrar và registrant account không; domain alias hoặc subdomain có expiry riêng hay không.
- Certificate trong inventory có đúng serial/fingerprint đang được endpoint trình bày không.
- Endpoint có nhiều VIP, region, load balancer hoặc replica; probe có kiểm tra hết các đường phục vụ quan trọng không.
- Certificate chain có intermediate hết hạn sớm hơn leaf certificate không.
- Credential có bị rotate hoặc revoke trước ngày expiry không; metadata có cập nhật sau thao tác không.
- Consumer nào vẫn dùng credential cũ; secret store có version stale hoặc cache không?
- Timestamp có timezone và đơn vị đúng không; giây và mili giây có bị nhầm không?
- Exporter có scrape stale value sau khi asset đã bị xóa hoặc thay thế không?
- Auto-renew status là enabled thật ở provider hay chỉ là cấu hình local?

Khi tài sản không còn dùng, hãy xác nhận không có consumer, endpoint hoặc integration nào còn phụ thuộc trước khi loại khỏi inventory. Nếu bỏ tài sản chỉ vì probe không thấy nó, có thể bỏ sót một endpoint đang tạm thời không truy cập được.

## 13. Dashboard và notification có thể hành động

Dashboard expiry nên cho người vận hành thấy danh sách việc cần làm, không chỉ một biểu đồ số lượng ngày còn lại. Các cột hữu ích:

- Asset type và tên/hostname/ref an toàn.
- Service, environment, owner team và contact.
- Expiry date và số ngày còn lại.
- Provider/issuer/registrar và trạng thái auto-renew.
- Renewal/rotation status, lần chạy cuối và lỗi gần nhất.
- Endpoint/consumer đã xác minh phiên bản mới hay chưa.
- Ticket/change/incident đang xử lý.
- Runbook và hành động tiếp theo.

Notification nên nêu asset ref, owner, thời gian còn lại, nguồn expiry, trạng thái renewal, service bị ảnh hưởng và bước đầu tiên. Không gửi private key, API token hoặc nội dung secret trong alert. Nếu asset không có owner, notification cần route tới nhóm phân loại ownership thay vì chỉ ghi “unknown”.

### Ví dụ notification

```text
[TICKET][HIGH] API credential của payments còn 14 ngày

Asset: payments-api-key-primary
Service/environment: payments / production
Owner: payments-platform
Expiry: 2026-12-15 00:00 UTC
Nguồn: secret manager metadata
Rotation status: chưa ghi nhận consumer nào xác minh key mới

Hành động đầu tiên:
1. Xác nhận danh sách consumer và owner.
2. Tạo credential mới với quyền tối thiểu.
3. Triển khai overlap và kiểm tra authentication.
4. Chỉ revoke key cũ sau khi xác nhận mọi consumer đã chuyển đổi.

Runbook: https://runbooks.example/credential-rotation
```

Ví dụ nội dung minh họa; trong production, thời gian, owner, trạng thái và URL phải được lấy từ nguồn thực tế.

## 14. Runbook xử lý chứng chỉ sắp hết hạn

Runbook certificate cần trả lời:

1. Endpoint nào trình bày certificate và service nào phụ thuộc?
2. Issuer, serial, SAN, chain và `notAfter` hiện tại là gì?
3. Ai sở hữu certificate, CA account và quy trình cấp mới?
4. Renewal tự động hay thủ công; lỗi gần nhất ở ACME challenge, permission hay quota?
5. Cert mới sẽ được deploy vào secret store, ingress, load balancer hay workload bằng cách nào?
6. Có cần reload/restart không; ảnh hưởng tới kết nối đang mở thế nào?
7. Cách xác minh từng region/replica đã trình bày cert mới?
8. Cách rollback nếu cert mới sai SAN, chain hoặc key pair?
9. Khi nào có thể revoke hoặc xóa cert cũ?
10. Điều kiện đóng ticket/alert và cập nhật inventory là gì?

Các lệnh kiểm tra OpenSSL minh họa:

```bash
openssl s_client -connect api.example.com:443 -servername api.example.com </dev/null
```

```bash
openssl s_client -connect api.example.com:443 -servername api.example.com </dev/null 2>/dev/null \
  | openssl x509 -noout -subject -issuer -serial -dates -ext subjectAltName
```

Không đưa private key vào command line hoặc output log. Khi kiểm tra chain, dùng đúng SNI và trust store tương ứng client. Một chứng chỉ trả về từ `openssl s_client` chưa tự chứng minh mọi client đều tin cậy; cần xác minh chain/hostname và probe theo môi trường sử dụng thật.

## 15. Runbook xử lý domain sắp hết hạn

Runbook domain nên có:

- Registrar, account owner và quy trình truy cập khẩn cấp.
- Registrant contact, email recovery và payment method được kiểm tra theo chính sách bảo mật.
- Ngày expiry theo registrar/registry và trạng thái auto-renew.
- Thời hạn grace/redemption và hệ quả nếu bỏ lỡ.
- Nameserver hiện tại, DNSSEC/DS record, DNS provider và người sở hữu zone.
- Các service, certificate, redirect URI, email và webhook phụ thuộc domain.
- Ticket/change reference, người phê duyệt và bằng chứng gia hạn.
- Bước xác minh DNS delegation và truy cập website/API sau renewal.

Không lưu password registrar hoặc recovery code trong runbook. Lưu liên kết tới password manager/secret manager có kiểm soát quyền. Gia hạn domain xong cần xác minh trạng thái tại registrar và phân giải DNS từ nhiều resolver; không chỉ dựa vào email xác nhận thanh toán.

## 16. Runbook xoay vòng credential

Runbook credential phải lập bản đồ consumer trước khi thay đổi:

1. Tìm tất cả workload, job, CI pipeline, integration và operator đang dùng credential.
2. Xác định quyền hiện tại, scope và thời hạn của key cũ.
3. Tạo key mới trong secret manager với quyền tối thiểu và metadata expiry.
4. Cập nhật một consumer/canary trước, xác minh auth success và business transaction.
5. Triển khai lần lượt các consumer còn lại; theo dõi auth failure, rate limit và dependency error.
6. Xác nhận không còn sử dụng key cũ qua audit/last-used data nếu có.
7. Revoke key cũ; kiểm tra không còn request hợp lệ nào phụ thuộc key đó.
8. Cập nhật inventory, expiry mới, owner, rotation timestamp và ticket.

Nếu phát hiện credential bị lộ, xử lý như incident bảo mật theo quy trình riêng: giới hạn quyền, revoke/rotate khẩn cấp, kiểm tra audit access và phạm vi sử dụng. Không chờ tới expiry threshold mới hành động.

## 17. Kiểm thử cảnh báo expiry và quy trình gia hạn

Một hệ thống chỉ kiểm tra timestamp sẽ không chứng minh renewal hoạt động. Cần kiểm thử toàn bộ vòng đời:

1. **Certificate sắp hết hạn:** đưa cert thử nghiệm vào mốc 60/30/14/7 ngày; xác nhận alert firing và route đúng owner.
2. **Certificate chain:** thử leaf còn hạn nhưng intermediate hết hạn sớm; xác nhận probe phát hiện cert sớm nhất hoặc lỗi chain.
3. **Hostname mismatch:** dùng cert không có SAN phù hợp; xác nhận TLS health alert độc lập với expiry alert.
4. **Một replica chưa cập nhật:** deploy cert mới trên một phần endpoint; xác nhận probe phát hiện node/region vẫn dùng cert cũ.
5. **Renewal job thất bại:** mô phỏng lỗi permission, DNS challenge hoặc provider API; xác nhận job failure alert và expiry warning không bị mất.
6. **Domain auto-renew:** kiểm tra metadata registrar, payment failure và expiry timestamp; xác nhận trạng thái unknown được cảnh báo.
7. **DNS delegation:** mô phỏng NS/DNSSEC sai trong môi trường thử; xác nhận DNS probe thất bại dù domain còn hạn.
8. **Credential rotation overlap:** tạo key mới, chuyển canary, chuyển toàn bộ consumer và revoke key cũ; xác nhận mỗi bước có event.
9. **Consumer còn dùng key cũ:** giữ một consumer test ở version cũ; xác nhận kiểm tra rotation chưa cho phép đóng ticket.
10. **Exporter mất dữ liệu:** dừng exporter hoặc API registrar; xác nhận freshness/scrape alert phát hiện mất quan sát.
11. **Owner không tồn tại:** xóa owner khỏi bản ghi thử; xác nhận route tới queue quản lý inventory.
12. **Timestamp/unit sai:** gửi timestamp mili giây thay vì giây hoặc timezone không rõ; xác nhận validation ngăn cảnh báo sai.
13. **Resolved sau gia hạn:** cấp và triển khai cert/key mới; xác nhận alert chỉ resolved sau khi endpoint/consumer thực tế được xác minh.
14. **Không lộ bí mật:** kiểm tra metrics, logs, notification và ticket; xác nhận không có private key, token hoặc secret value.

Đo tỷ lệ tài sản có owner, tỷ lệ expiry có nguồn dữ liệu mới, số renewal thất bại, số asset được gia hạn thành công trước lead time, số incident do expiry, số endpoint còn trình bày cert cũ và số consumer còn dùng credential cũ. Các chỉ số này cho thấy chất lượng inventory và quy trình rotation, không chỉ số lượng alert.

## 18. Mẫu đặc tả theo dõi expiry

```text
Asset ID / asset type:
Service / environment / criticality:
Hostname/domain/credential reference (không chứa secret):
Owner team và escalation contact:
Provider / issuer / registrar / secret manager:
Expiry timestamp và timezone:
Nguồn dữ liệu authoritative:
Last verified at / inventory freshness:
Endpoint/consumer đang sử dụng:
Certificate SAN/chain hoặc credential scope:
Auto-renew/rotation method:
Renewal job status và lần thành công gần nhất:
Lead time cần thiết:
Warning/ticket thresholds:
Urgent/page threshold:
Fallback nếu renewal thất bại:
Runbook/dashboard:
Ticket/change reference:
Điều kiện xác minh sau renewal:
Điều kiện revoke/xóa tài sản cũ:
Kịch bản kiểm thử:
Người phê duyệt và ngày review:
```

Trước khi đưa alert vào production, hãy xác nhận tài sản có inventory và owner; ngày hết hạn đến từ nguồn đáng tin cậy; endpoint hoặc consumer được kiểm tra thực tế; lead time đủ cho approval, renewal, deployment và verification; cảnh báo sớm tạo ticket đúng nhóm; expiry gần hoặc renewal thất bại được nâng mức theo impact; và sau khi gia hạn, toàn bộ endpoint/consumer đã dùng tài sản mới trước khi đóng công việc. Khi theo dõi được cả expiry lẫn trạng thái rotation, đội vận hành có thể xử lý rủi ro có kế hoạch trước khi nó trở thành gián đoạn dịch vụ.
