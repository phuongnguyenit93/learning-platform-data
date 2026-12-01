# Phân tách dữ liệu, quyền truy cập và kênh giữa các bên thuê

Trong một nền tảng giám sát dùng chung, nhiều khách hàng hoặc đơn vị độc lập có thể cùng gửi metric, log, alert và notification vào một hệ thống. Nếu tenant chỉ được phân biệt bằng một label nhưng quyền truy vấn, API, silence, rule và receiver không được giới hạn tương ứng, người dùng của tenant này có thể xem dữ liệu hoặc nhận thông báo của tenant khác. Đây là lỗi ranh giới bảo mật, không chỉ là lỗi cấu hình dashboard.

Trong `DEVOPS_ALERTING_STRATEGY`, thiết kế multi-tenant phải bảo vệ toàn bộ vòng đời cảnh báo: nhận dữ liệu, lưu trữ, truy vấn, đánh giá rule, quản lý alert/silence, định tuyến và gửi notification. Bài học này trình bày cách xác định tenant identity đáng tin cậy, chọn mô hình cô lập, kiểm soát quyền theo tenant và resource, tách kênh nhận, quản lý secret, áp dụng quota, lưu audit trail và kiểm thử tình huống truy cập chéo tenant.

## 1. Xác định ranh giới tenant và tài sản cần bảo vệ

Tenant là một miền quản trị và dữ liệu độc lập, chẳng hạn một khách hàng SaaS, một business unit hoặc một tổ chức sử dụng chung nền tảng. Tenant không nhất thiết trùng với team trực vận hành. Một tenant có thể có nhiều team; một đội platform có thể quản lý hạ tầng cho nhiều tenant nhưng chỉ được xem dữ liệu theo quyền được cấp.

Trước khi thiết kế, xác định tài sản thuộc từng tenant:

- Metric, log, trace và event nguồn.
- Alert rules, recording rules, alert instances và lịch sử firing/resolved.
- Silence, inhibition policy và các cấu hình route do tenant quản lý.
- Dashboard, query history, report và export.
- Notification payload, incident/ticket và acknowledgement history.
- Receiver endpoint, channel membership, credential và secret.
- Audit log, retention policy và dữ liệu phục vụ billing/quota.

Một ranh giới tenant an toàn phải trả lời được: ai được ghi dữ liệu cho tenant nào, ai được truy vấn dữ liệu nào, ai được thay đổi rule/silence/route nào, và notification có thể được gửi tới những endpoint nào. Chỉ thêm `tenant_id` vào metric hoặc JSON payload mà không áp dụng kiểm soát ở các lớp này là chưa đủ.

## 2. Xác thực tenant identity từ nguồn tin cậy

Tenant identity phải được suy ra từ danh tính đã xác thực hoặc từ một gateway đáng tin cậy. Không tin tenant ID do client tự khai trong query parameter, header tùy ý, alert label hoặc notification payload.

Một luồng ingest an toàn có thể là:

1. Client xác thực bằng credential/service identity được cấp cho tenant.
2. API gateway xác minh credential và ánh xạ nó tới tenant ID trong registry.
3. Gateway ghi tenant context vào metadata nội bộ hoặc token đã ký.
4. Ingestion service xác minh context và gắn tenant identity vào dữ liệu.
5. Storage layer lưu dữ liệu trong namespace/partition của tenant.
6. Query và notification services lấy tenant context từ authorization layer, không lấy từ tham số do người dùng tự chọn.

Ví dụ metadata nội bộ:

```json
{
  "tenant_id": "tenant-acme",
  "principal_id": "svc-monitoring-ingest",
  "environment": "production",
  "auth_context_version": 3
}
```

Đây là ví dụ về context sau xác thực, không phải payload mà client được quyền tự đặt. Nếu tenant ID trong header không khớp với tenant gắn với credential, từ chối request và ghi audit event. Không âm thầm ghi dữ liệu sang tenant được nêu trong payload.

## 3. Chọn mô hình cô lập phù hợp

Có nhiều mức cô lập. Chọn theo yêu cầu bảo mật, quy mô, chi phí vận hành và khả năng nền tảng:

| Mô hình | Cách tổ chức | Ưu điểm | Điểm cần kiểm soát |
|---|---|---|---|
| Dedicated stack | Mỗi tenant có Prometheus/Alertmanager hoặc stack riêng | Ranh giới vận hành rõ, giảm nguy cơ truy vấn chéo | Chi phí, nâng cấp, capacity và quản lý cấu hình tăng theo tenant |
| Dedicated namespace/storage | Dùng chung control plane nhưng tách namespace hoặc bucket/database | Cô lập dữ liệu tốt hơn với chi phí vừa phải | Mọi API/query path phải thực thi namespace scope |
| Shared multi-tenant backend | Dùng chung backend có tenant-aware authentication, authorization và query enforcement | Hiệu quả tài nguyên, dễ quản lý số lượng tenant lớn | Gateway và storage enforcement trở thành ranh giới bảo mật trọng yếu |
| Hybrid | Tenant lớn/nhạy cảm dùng stack riêng, tenant còn lại dùng shared backend | Cân bằng isolation và chi phí | Cần quản lý chính sách đồng nhất giữa các mô hình |

Không có một mô hình đúng cho mọi tổ chức. Nếu nền tảng không có tenant-aware enforcement đã được kiểm chứng, dedicated stack hoặc namespace riêng có thể giảm bề mặt lỗi. Nếu dùng shared backend, tenant scope phải được áp dụng ở cả ingest, query, rule evaluation, alert state, silence API và notification dispatch.

## 4. Không coi label hoặc external label là cơ chế bảo mật

Prometheus labels và external labels hữu ích cho phân loại, federation và routing. Chúng không tự tạo ranh giới truy cập.

Ví dụ:

```yaml
global:
  external_labels:
    tenant: tenant-acme
    environment: production
```

Label `tenant` có thể giúp nhận diện dữ liệu, nhưng nếu người dùng có thể truy vấn trực tiếp backend không có authorization hoặc có thể ghi label tùy ý, họ vẫn có thể xem hoặc giả mạo dữ liệu tenant khác. External labels cũng không thay thế authentication, authorization hay storage partition.

Nếu shared backend sử dụng tenant label:

- Tenant context phải được gắn bởi gateway tin cậy.
- Backend phải buộc mọi query có tenant scope.
- Không cho client ghi đè tenant label đã được xác thực.
- Không cho query API bỏ qua tenant selector bằng cách xóa matcher.
- Kiểm thử cả instant query, range query, federation, remote read và export.

Một label hữu ích cho routing không đồng nghĩa nó là một security boundary.

## 5. Phân tách dữ liệu ở lớp lưu trữ và truy vấn

Mọi đường đọc phải giới hạn dữ liệu theo tenant đã xác thực. Cách triển khai có thể là database/schema riêng, partition/bucket riêng, row-level security hoặc tenant-aware query gateway.

Ví dụ bảng dữ liệu có tenant key:

```sql
CREATE TABLE alert_events (
    tenant_id       VARCHAR(100) NOT NULL,
    event_id        VARCHAR(200) NOT NULL,
    alert_name      VARCHAR(200) NOT NULL,
    occurred_at     TIMESTAMP NOT NULL,
    payload         JSONB NOT NULL,
    PRIMARY KEY (tenant_id, event_id)
);
```

Mọi truy vấn phải bao gồm tenant context lấy từ authorization layer:

```sql
SELECT event_id, alert_name, occurred_at, payload
FROM alert_events
WHERE tenant_id = :authorized_tenant_id
  AND occurred_at >= :from_time
  AND occurred_at < :to_time;
```

Không nhận `authorized_tenant_id` từ request body. Giá trị phải đến từ principal đã xác thực. Với database hỗ trợ row-level security, có thể dùng policy ở database như lớp phòng thủ bổ sung; vẫn cần kiểm tra connection pool không làm rò context giữa hai request/transaction.

Các đường truy vấn cần được rà soát gồm dashboard, API, ad hoc query, alert rule evaluation, report export, search, backup restore và support tooling. Một endpoint export bị bỏ quên có thể phá vỡ isolation dù dashboard đã lọc đúng.

## 6. Ngăn tenant context bị rò qua connection pool và cache

Connection pool và cache có thể giữ state giữa các request. Nếu tenant context được lưu trong session hoặc transaction mà không được reset, request của tenant B có thể kế thừa context của tenant A.

Các nguyên tắc:

- Thiết lập tenant context trong transaction trước khi chạy query.
- Dùng transaction-local setting nếu database hỗ trợ.
- Reset session state trước khi trả connection về pool.
- Không dùng biến global hoặc thread-local mà không có cleanup chắc chắn.
- Cache key phải bao gồm tenant scope khi dữ liệu không dùng chung.
- Cache invalidation và background refresh phải giữ tenant identity.
- Không chia sẻ object chứa tenant-specific data giữa request khác tenant.

Ví dụ cache key an toàn hơn:

```text
cache_key = tenant_id + ":" + resource_type + ":" + resource_id
```

Nếu resource thực sự dùng chung giữa tenant theo thiết kế sản phẩm, phải có chính sách chia sẻ rõ ràng và kiểm tra quyền; không bỏ tenant khỏi cache key chỉ để tăng hit rate.

## 7. Thiết kế RBAC/ABAC theo tenant và resource

Role cần giới hạn cả hành động lẫn phạm vi dữ liệu. Ví dụ:

| Role | Phạm vi | Quyền điển hình |
|---|---|---|
| Tenant Viewer | Một tenant | Xem dashboard, alert và incident của tenant |
| Tenant Responder | Một tenant | Acknowledge/annotate incident và xem runbook được cấp |
| Tenant Alert Admin | Một tenant | Quản lý rule, silence và receiver trong policy cho phép |
| Tenant Security Admin | Một tenant | Quản lý thành viên, credential và audit export theo quyền |
| Platform Operator | Các tenant được phân công | Vận hành nền tảng; truy cập dữ liệu tenant theo nhiệm vụ và audit |
| Platform Security Admin | Toàn nền tảng | Quản lý policy và điều tra sự cố với kiểm soát đặc biệt |

RBAC có thể được bổ sung ABAC dựa trên thuộc tính như `tenant_id`, `environment`, `service`, `region` và mức độ nhạy cảm. Ví dụ responder chỉ được acknowledge incident của tenant mình và environment production đã được cấp.

Áp dụng nguyên tắc least privilege:

- Viewer không được tạo silence hoặc thay route.
- Responder không được thay credential receiver.
- Tenant admin không được xem tenant khác.
- Platform operator không mặc nhiên được đọc mọi payload nhạy cảm.
- Service account chỉ có quyền ingest hoặc gửi notification cần thiết.

Kiểm tra quyền ở server/API, không dựa vào việc ẩn nút trong UI. Mỗi endpoint phải xác minh cả principal, tenant scope, resource ownership và action.

## 8. Phân tách alert rules và quyền thay đổi cấu hình

Rule của tenant cần được xác định owner và namespace. Với shared rule engine, mỗi rule group phải gắn tenant scope không thể bị tenant khác sửa hoặc giả mạo.

Các câu hỏi khi thiết kế:

- Ai có quyền tạo, sửa, xóa và deploy rule?
- Rule có thể truy vấn dữ liệu ngoài tenant không?
- Recording rule có giữ tenant scope sau aggregation không?
- Rule evaluation chạy bằng service identity nào?
- Tenant có thể đặt label `team`, `receiver` hoặc `severity` để vượt policy không?
- Rule validation có kiểm tra selector và giới hạn tài nguyên không?

Nếu tenant được viết PromQL tùy ý trên shared backend, query phải được giới hạn theo tenant ở lớp thực thi, không chỉ yêu cầu tác giả nhớ thêm matcher. Cần giới hạn thời gian, số series, range và concurrency để một tenant không làm cạn tài nguyên của tenant khác.

Đối với cấu hình do platform quản lý, tách quyền authoring khỏi quyền deploy production. Thay đổi route, inhibition hoặc receiver có thể ảnh hưởng nhiều tenant và cần review theo policy toàn nền tảng.

## 9. Cô lập alert state, silence và inhibition

Alert state và suppression policy cũng là dữ liệu tenant. Nếu Alertmanager hoặc API quản trị được dùng chung, cần bảo đảm một tenant không thể xem, tạo, cập nhật hoặc kết thúc silence của tenant khác.

Các lựa chọn:

- Dùng Alertmanager instance riêng cho từng tenant.
- Dùng sản phẩm/backend có multi-tenancy và authorization được hỗ trợ rõ ràng.
- Đặt tenant-aware gateway trước API và UI, kiểm tra mọi request theo tenant scope.
- Tách silence storage và policy namespace theo tenant nếu kiến trúc cho phép.

Không giả định một label `tenant` trong alert tự động khiến Alertmanager API trở thành tenant-aware. Cần xác minh tính năng thực tế của phiên bản hoặc sản phẩm đang triển khai. Nếu không thể cưỡng chế authorization ở lớp Alertmanager, không mở API trực tiếp cho tenant; cung cấp API facade có kiểm soát hoặc tách instance.

Inhibition source/target phải giữ tenant scope. Alert source của tenant A tuyệt đối không được chặn target của tenant B chỉ vì `cluster` hoặc `service` trùng tên. Có thể đưa tenant identity vào matcher/equality khi kiến trúc hỗ trợ, nhưng enforcement vẫn phải nằm ở ranh giới tin cậy.

## 10. Phân tách notification channel và receiver

Một lỗi phổ biến là dữ liệu alert được cô lập nhưng notification lại gửi tới channel dùng chung. Nội dung page có thể chứa tên service, tenant, region, incident ID, URL dashboard hoặc thông tin vận hành nhạy cảm.

Mỗi tenant nên có receiver/channel scope rõ ràng:

- Receiver được ánh xạ tới tenant và environment đã xác thực.
- Credential/API token riêng cho tenant hoặc được quản lý bởi integration service có tenant scope.
- Channel membership chỉ gồm người được tenant cấp quyền.
- Webhook endpoint được đăng ký và xác minh ownership.
- Notification template chỉ đưa dữ liệu mà nhóm nhận được phép xem.
- Ticket/incident được tạo trong workspace/project của đúng tenant.

Ví dụ cấu hình receiver minh họa:

```yaml
receivers:
  - name: tenant-acme-paging
    webhook_configs:
      - url: "https://notify.example.invalid/tenant-acme/paging"
        send_resolved: true

  - name: tenant-contoso-paging
    webhook_configs:
      - url: "https://notify.example.invalid/tenant-contoso/paging"
        send_resolved: true
```

Các URL là placeholder, không phải endpoint thật. Trong hệ thống thực tế, credential cần được lưu trong secret manager hoặc cơ chế secret an toàn; không commit token vào YAML. Nếu dùng receiver service chung, service đó phải xác thực tenant context và chọn credential/channel từ registry tin cậy.

## 11. Không cho tenant tự gửi notification tới endpoint tùy ý

Nếu tenant được tự cấu hình webhook URL, hệ thống có thể trở thành đường SSRF hoặc kênh rò dữ liệu. Endpoint có thể trỏ tới địa chỉ nội bộ, metadata service hoặc một tenant khác.

Trước khi cho phép đăng ký receiver:

- Xác thực quyền sở hữu endpoint bằng challenge hoặc quy trình admin.
- Chặn loopback, link-local, private network và địa chỉ metadata theo policy.
- Resolve DNS và kiểm tra lại địa chỉ đích khi kết nối để giảm DNS rebinding.
- Chỉ cho phép scheme/port theo danh sách được duyệt.
- Dùng TLS và xác minh chứng thư.
- Giới hạn redirect hoặc không theo redirect tùy integration.
- Giới hạn payload, timeout, concurrency và retry.
- Không gửi secret hoặc dữ liệu tenant khác trong test notification.
- Audit việc tạo, thay đổi và xóa receiver.

Nếu nền tảng chỉ hỗ trợ danh sách channel được quản lý tập trung, giữ allowlist đó và cung cấp quy trình yêu cầu thay đổi. Không bỏ qua kiểm tra endpoint chỉ vì người cấu hình đã đăng nhập.

## 12. Quản lý secret và credential theo tenant

Credential của tenant A không được dùng để gửi notification hoặc truy vấn dữ liệu của tenant B. Secret cần có owner, scope, thời hạn và quy trình rotation.

Quy tắc cơ bản:

- Mỗi tenant/integration có secret riêng hoặc token được cấp scope rõ ràng.
- Lưu secret trong secret manager, không lưu plaintext trong Git, alert labels hoặc annotations.
- Chỉ notification worker cần gửi tới receiver mới được đọc secret tương ứng.
- Log không ghi token, authorization header hoặc URL có embedded credential.
- Rotation có thể diễn ra không làm mất page trong khoảng chuyển đổi.
- Thu hồi secret phải vô hiệu hóa integration và phát audit event.
- Test credential không được dùng chung với production.

Nếu dùng credential chung ở một gateway trung gian, gateway phải thực thi mapping tenant-to-destination và không cho caller chọn credential tùy ý. Đây là một điểm tập trung rủi ro cần được giám sát và review quyền truy cập chặt chẽ.

## 13. Bảo vệ nội dung notification và dữ liệu nhạy cảm

Alert notification thường được gửi qua hệ thống bên ngoài như chat, email, SMS hoặc paging provider. Chỉ đưa dữ liệu tối thiểu cần thiết để người nhận nhận biết và hành động.

Không nên gửi:

- Access token, password, connection string hoặc secret.
- Payload request/response có dữ liệu cá nhân hoặc tài chính.
- SQL text hoặc stack trace chứa dữ liệu nhạy cảm.
- URL dashboard có token hoặc quyền truy cập nhúng.
- Incident ID hoặc tenant metadata của tổ chức khác.

Nên gửi summary đã chuẩn hóa, service/region trong phạm vi tenant, severity, thời điểm, runbook link được bảo vệ và một reference để mở incident qua hệ thống xác thực. Link phải kiểm tra authorization khi truy cập; không coi URL khó đoán là biện pháp bảo mật.

Template cần xử lý dữ liệu không tin cậy để tránh markdown/HTML injection, link giả mạo hoặc nội dung làm người trực hiểu sai. Escaping phải phù hợp với định dạng channel đích.

## 14. Tách routing policy theo tenant

Route tree phải xác định tenant trước khi chọn receiver. Nếu dùng shared Alertmanager, label tenant có thể hỗ trợ routing nhưng không thay thế authorization.

Ví dụ route minh họa:

```yaml
route:
  receiver: platform-unrouted-alerts
  routes:
    - matchers:
        - tenant="tenant-acme"
      receiver: tenant-acme-paging
      routes:
        - matchers:
            - severity="critical"
          receiver: tenant-acme-paging

    - matchers:
        - tenant="tenant-contoso"
      receiver: tenant-contoso-paging
```

Đây chỉ là ví dụ cấu trúc routing, không phải ranh giới bảo mật hoàn chỉnh. Cần xác nhận tenant label do gateway tin cậy gắn, không do tenant tự giả mạo. Route mặc định phải xử lý alert thiếu tenant hoặc tenant không hợp lệ bằng cách đưa vào queue triage an toàn, không gửi vào receiver của một tenant ngẫu nhiên.

Không để `continue: true` hoặc route sibling làm notification của tenant này được gửi thêm tới receiver tenant khác. Kiểm thử route matching với tenant hợp lệ, tenant không tồn tại, label thiếu và label giả mạo.

## 15. Quản lý silence và maintenance theo tenant

Tenant responder chỉ nên tạo silence trong tenant scope được cấp. Silence cần lưu tenant identity, principal, lý do, matcher, start/end time và change/incident reference.

Một silence của tenant A không được match alert của tenant B dù service, cluster hoặc alertname trùng nhau. Trong shared namespace, matcher cần có tenant scope do hệ thống tin cậy gắn; authorization layer cũng phải ngăn tenant A truy vấn hoặc sửa Silence ID của tenant B.

Không cho tenant tạo silence không có thời hạn hoặc silence toàn nền tảng. Nếu có yêu cầu maintenance rộng, cần platform approval, phạm vi cụ thể, người chịu trách nhiệm và audit trail. Khi tenant bị suspend hoặc xóa, xử lý silence và alert state theo retention/lifecycle policy để tránh cấu hình cũ tiếp tục chặn cảnh báo.

## 16. Quota và ngăn noisy neighbor

Một tenant có thể vô tình hoặc cố ý tạo quá nhiều series, alert, silence, query hoặc notification. Nếu mọi tenant dùng chung tài nguyên không có quota, một tenant noisy có thể làm giảm chất lượng cảnh báo của tenant khác.

Có thể đặt quota/limit theo tenant cho:

- Số active time series và ingestion rate.
- Số alert rules, rule evaluation cost và query concurrency.
- Số alert instances và notification groups.
- Số silence đang active và thời hạn tối đa.
- Số webhook/receiver và delivery attempts.
- Queue depth, retry budget và API rate.
- Storage retention và export volume.

Quota cần có cảnh báo trước ngưỡng, phản hồi rõ khi vượt giới hạn và cơ chế bảo vệ tài nguyên nền tảng. Không áp dụng limiter chung khiến tenant critical bị ảnh hưởng bởi tenant khác. Dành capacity hệ thống cho platform meta-alert và page khẩn cấp.

Rate limit không được âm thầm bỏ notification quan trọng. Khi tenant vượt quota, ghi nhận sự kiện, thông báo tới admin đúng tenant và cung cấp đường nâng quota hoặc xử lý nguyên nhân. Quota cũng cần được đo để tránh một tenant gây noisy-neighbor ảnh hưởng toàn bộ dịch vụ.

## 17. Audit log cho hành động bảo mật và vận hành

Các hành động sau cần audit:

- Tạo/sửa/xóa API key, service account và role assignment.
- Thay đổi tenant membership hoặc quyền platform operator.
- Tạo/sửa/xóa alert rule, route, inhibition và silence.
- Đăng ký hoặc thay receiver, webhook URL, channel membership và secret.
- Query/export dữ liệu nhạy cảm hoặc thao tác support cross-tenant.
- Thay đổi retention, quota hoặc tenant lifecycle state.
- Từ chối truy cập do tenant mismatch hoặc authorization failure.

Audit event nên ghi actor, tenant scope, action, resource ID, timestamp, kết quả, correlation ID và lý do. Không ghi secret hoặc payload nhạy cảm vào audit log. Log cần chống sửa đổi theo mức độ yêu cầu, có retention rõ và chỉ nhóm được cấp quyền mới được đọc.

Truy cập hỗ trợ cross-tenant cần có ticket/incident reference, lý do, thời hạn và audit. Break-glass access phải được phê duyệt theo policy, giới hạn thời gian và review sau khi sử dụng.

## 18. Tenant lifecycle: tạo, chuyển đổi, suspend và xóa

Ranh giới tenant cần được duy trì trong toàn bộ vòng đời:

**Provisioning:** tạo tenant ID bất biến, namespace/storage, role mặc định, quota, receiver registry và audit scope trước khi ingest dữ liệu.

**Configuration change:** thay đổi route, receiver hoặc quyền phải có owner, review và audit. Tránh tái sử dụng tenant ID đã xóa.

**Suspension:** ngăn credential mới, quyết định alert nào vẫn cần gửi cho security/billing, xử lý queue tồn đọng và thông báo admin tenant theo chính sách.

**Offboarding/deletion:** xác định retention, export, xóa dữ liệu, secret revocation, webhook de-registration, silence cleanup và bằng chứng hoàn tất. Không xóa audit record bắt buộc.

**Restore:** khi khôi phục backup, giữ tenant ownership và kiểm tra không trộn namespace hoặc credential giữa tenant.

Tenant ID nên ổn định và không được gán lại cho một tổ chức khác. Nếu tên tenant thay đổi, giữ internal ID và cập nhật display name qua registry.

## 19. Kiểm thử truy cập chéo tenant

Kiểm thử isolation cần xác minh cả truy cập được phép và truy cập bị từ chối. Tối thiểu có các trường hợp:

1. Principal tenant A truy vấn metric/alert của A: được phép.
2. Principal tenant A truy vấn tenant B bằng query parameter hoặc matcher: bị từ chối hoặc chỉ trả dữ liệu A theo policy.
3. Tenant A gửi payload tự khai `tenant_id=B`: ingest từ chối hoặc ghi vào tenant A theo context đã xác thực, không ghi vào B.
4. Tenant A truy cập dashboard/export/report của B: bị từ chối.
5. Tenant A đọc, sửa hoặc kết thúc Silence ID thuộc B: bị từ chối.
6. Tenant A thay route/receiver của B: bị từ chối.
7. Alert tenant A firing: notification chỉ tới channel/receiver A.
8. Tenant A giả mạo label hoặc route field để gửi tới receiver B: bị chặn.
9. Tenant A dùng cache key trùng resource ID của B: không đọc được cached data của B.
10. Hai request A/B dùng chung connection pool: transaction context không bị rò.
11. Tenant A vượt quota: không làm queue critical hoặc query capacity của B bị cạn theo policy.
12. Platform support dùng break-glass: quyền giới hạn, audit đầy đủ và hết hạn đúng lúc.
13. Tenant bị suspend: credential, receiver và silence xử lý theo lifecycle policy.
14. Restore backup: dữ liệu vẫn thuộc tenant ban đầu và không xuất hiện ở tenant khác.

Test nên dùng hai tenant fixture có dữ liệu dễ nhận diện nhưng không chứa thông tin thật. Kiểm tra API response, database query, notification receiver và audit log; chỉ test UI là chưa đủ.

## 20. Kiểm thử notification channel isolation

Để xác minh kênh không bị trộn:

- Tạo alert test riêng cho từng tenant với nội dung marker khác nhau.
- Gửi firing và resolved event qua pipeline thật ở staging.
- Kiểm tra receiver A chỉ nhận marker A, receiver B chỉ nhận marker B.
- Thử thay tenant label, route matcher, receiver name và webhook destination.
- Xác nhận notification template không hiển thị metadata tenant khác.
- Thử webhook endpoint không thuộc allowlist và địa chỉ private/internal.
- Xác minh credential rotation không làm event của tenant A chuyển sang channel B.
- Kiểm tra ticket/incident được tạo trong workspace đúng tenant.
- Kiểm tra retry/duplicate vẫn giữ nguyên tenant identity.

Lưu lại correlation ID và kết quả test để audit. Không gửi test notification có dữ liệu tenant thật tới channel production.

## 21. Những lỗi thường gặp

- **Tin `tenant_id` do client gửi:** caller có thể giả mạo tenant khác.
- **Dùng external label làm authorization:** metadata không tự ngăn truy cập chéo.
- **Chỉ lọc dashboard:** API, export, query hoặc Alertmanager silence endpoint có thể vẫn lộ dữ liệu.
- **Chung receiver credential:** lỗi mapping có thể gửi page hoặc payload sang tenant khác.
- **Tenant tự cấu hình webhook tùy ý:** tạo nguy cơ SSRF và exfiltration.
- **Không đưa tenant vào cache key:** dữ liệu của request trước có thể được trả cho tenant khác.
- **Connection pool không reset context:** session state rò qua request.
- **Inhibition thiếu tenant scope:** alert source của A có thể chặn target của B.
- **Silence ID không được authorization:** tenant có thể sửa silence của tenant khác.
- **Route default không an toàn:** alert thiếu tenant có thể đi vào channel của một tenant.
- **Không có quota:** noisy neighbor làm giảm độ tin cậy của nền tảng chung.
- **Platform operator có quyền quá rộng:** truy cập hỗ trợ không có lý do hoặc audit.
- **Notification chứa quá nhiều dữ liệu:** channel ngoài có thể làm lộ thông tin nhạy cảm.

## 22. Danh sách kiểm tra trước khi đưa tenant vào production

Với mỗi tenant, xác nhận:

- Tenant identity được lấy từ credential/principal tin cậy và bất biến chưa?
- Ingest không cho client ghi đè tenant scope chưa?
- Storage, query, dashboard, export và rule evaluation đều thực thi tenant boundary chưa?
- RBAC/ABAC giới hạn action và resource theo tenant chưa?
- Alert state, silence, inhibition và route được cô lập hoặc có authorization facade đã kiểm chứng chưa?
- Receiver, channel membership, webhook URL và credential có scope riêng chưa?
- Notification template chỉ chứa dữ liệu tối thiểu và link yêu cầu authorization chưa?
- Webhook destination được xác minh, allowlist và bảo vệ khỏi SSRF chưa?
- Cache, connection pool và background worker giữ tenant context an toàn chưa?
- Quota và noisy-neighbor protection có hoạt động không?
- Audit log ghi đủ hành động nhạy cảm mà không chứa secret chưa?
- Tenant lifecycle có provisioning, suspension, deletion và restore policy chưa?
- Cross-tenant query, silence, routing, cache, connection pool và notification tests đã pass chưa?
- Break-glass access có approval, expiry và post-review không?

Phân tách dữ liệu, quyền truy cập và kênh giữa các bên thuê đòi hỏi tenant identity được xác thực và được cưỡng chế ở mọi ranh giới. Khi storage/query, alert state, silence, route, receiver, secret và notification đều có scope riêng; quota và audit được vận hành; còn kiểm thử chủ động xác minh các đường truy cập chéo, nền tảng có thể dùng chung tài nguyên mà vẫn giữ được tính riêng tư và độ tin cậy cho từng tenant.
