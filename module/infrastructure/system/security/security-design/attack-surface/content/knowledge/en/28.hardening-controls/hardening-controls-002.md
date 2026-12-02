# Deny by default

## Mục tiêu bài học

Sau bài này, bạn có thể giải thích nguyên tắc deny by default; xác định nơi cần áp dụng mặc định từ chối trong network, identity, application, data, cloud và container; thiết kế allow rule có scope rõ ràng; quản lý exception có owner và thời hạn; đồng thời triển khai policy an toàn qua test, staged rollout và monitoring. Bạn cũng sẽ biết cách tránh các lỗi thường gặp như wildcard allow, implicit trust, policy shadowing, fail-open và exception tồn tại vô thời hạn.

## 1. Deny by default là gì?

**Deny by default** (mặc định từ chối) là nguyên tắc thiết kế trong đó một request, kết nối, hành động hoặc quyền truy cập bị từ chối nếu không có rule rõ ràng cho phép nó.

Thay vì giả định mọi thứ được phép trừ khi bị chặn, hệ thống bắt đầu từ trạng thái không có quyền. Một hành động chỉ được thực hiện khi policy xác nhận actor, resource, operation và context đáp ứng điều kiện.

Ví dụ:

- Firewall chặn mọi inbound traffic, sau đó chỉ mở listener cần thiết.
- Service chỉ cho phép workload identity cụ thể gọi API.
- API route yêu cầu authentication và authorization rõ ràng.
- Database query chỉ trả row thuộc tenant được xác minh.
- Kubernetes NetworkPolicy chặn traffic giữa các pod trừ các flow được khai báo.
- Cloud IAM chỉ cấp action trên resource cần thiết.
- Object storage không public trừ object hoặc access path được phê duyệt.
- CI/CD pipeline chỉ cho phép deploy từ branch, artifact và identity đáp ứng policy.

Deny by default không có nghĩa chặn mọi hoạt động vô điều kiện. Nó yêu cầu mỗi quyền được mở phải có mục đích, scope, owner và bằng chứng kiểm tra.

## 2. Vì sao cần mặc định từ chối?

Hệ thống thay đổi liên tục: route mới, service mới, tenant mới, port mới, plugin mới hoặc identity mới có thể xuất hiện. Nếu mặc định allow, mỗi thành phần mới có thể tự động mở thêm đường truy cập mà không cần review.

Deny by default giúp:

- Giảm quyền truy cập vô tình do cấu hình thiếu hoặc sai.
- Ngăn route, port, API method hoặc resource mới được expose ngoài ý muốn.
- Giới hạn lateral movement khi một workload bị compromise.
- Giảm blast radius của credential hoặc service identity bị lộ.
- Bảo vệ tenant boundary và object ownership.
- Làm rõ các luồng giao tiếp hợp lệ giữa service.
- Phát hiện dependency mới khi traffic bị từ chối.
- Tạo policy dễ audit và review theo thay đổi.

Một allow rule rõ ràng giúp trả lời ai được gọi gì, trên resource nào, từ đâu, trong thời gian nào và vì lý do gì. Nếu hệ thống không thể xác định điều đó, request cần bị từ chối hoặc đưa vào quy trình exception.

## 3. Deny by default và least privilege

Hai nguyên tắc bổ trợ nhau:

- **Deny by default:** không có quyền nếu chưa được cấp rõ ràng.
- **Least privilege:** khi cấp quyền, chỉ cấp mức tối thiểu cần thiết.

Ví dụ, một worker cần đọc object trong bucket import của tenant hiện tại. Deny by default chặn mọi bucket access chưa khai báo; least privilege giới hạn worker vào prefix, action và tenant cần thiết. Chỉ bật một rule `storage:*` cho toàn account sẽ không đáp ứng least privilege dù policy đã explicit.

Đối với identity, network và data access, cần xác định scope theo:

- Principal hoặc source identity.
- Resource/service đích.
- Action hoặc protocol.
- Tenant/environment/account.
- Context như MFA, network zone hoặc thời gian.
- Thời hạn và điều kiện thu hồi.

## 4. Phạm vi áp dụng

Deny by default cần được áp dụng ở nhiều lớp, vì một lớp có thể bị bypass hoặc cấu hình sai.

| Lớp | Mặc định từ chối | Allow rule ví dụ |
|---|---|---|
| Network ingress | Không nhận kết nối mới | HTTPS từ load balancer được duyệt |
| Network egress | Không gọi đích tùy ý | DNS, IdP và API partner cần thiết |
| Identity/IAM | Không có permission | Role đọc đúng bucket hoặc queue |
| Application route | Route protected từ chối anonymous | User có scope gọi operation cụ thể |
| Object/data | Không đọc/sửa object ngoài quyền | Owner/member truy cập resource đúng tenant |
| Storage | Không public access | Service identity đọc prefix cụ thể |
| Container/cluster | Pod không tự giao tiếp mọi namespace | Service A gọi Service B trên port cần thiết |
| CI/CD | Không deploy từ nguồn không tin cậy | Protected branch và artifact đã verify |
| Admin/operations | Không có privileged session | JIT access có approval và expiry |

Không chỉ áp dụng ở perimeter. Một request đã đi qua gateway vẫn cần authorization tại service nhận và data layer.

## 5. Deny by default trong network

Network policy kiểm soát ai có thể kết nối tới listener và service.

### 5.1. Inbound

Mặc định chặn inbound connection mới, sau đó mở đúng listener cần thiết:

- Source range hoặc security group cụ thể.
- Destination IP/service và port cụ thể.
- Protocol cần thiết.
- Environment và trust zone phù hợp.
- Stateful return traffic theo semantics của firewall.

Không mở `0.0.0.0/0` hoặc toàn bộ internal CIDR chỉ vì một service không hoạt động. Xác định flow cần thiết từ dependency inventory và log, rồi tạo rule hẹp.

### 5.2. Outbound

Egress thường bị bỏ ngỏ vì ứng dụng cần gọi nhiều dependency. Tuy nhiên, egress unrestricted có thể cho phép workload bị compromise gọi command-and-control, metadata service hoặc exfiltrate data.

Xác định:

- DNS resolver và time service.
- Identity provider/token endpoint.
- Database, queue, object storage và internal API.
- Third-party API và vendor endpoint.
- Package/artifact registry trong build environment.
- Telemetry/monitoring collector.

Cho phép destination, port và protocol cần thiết. Với domain-based allowlist, cần đánh giá DNS rebinding, wildcard domain, proxy bypass và destination IP thay đổi.

### 5.3. Rule ordering và implicit allow

Một firewall có thể có rule ưu tiên, default action hoặc stateful behavior. Review toàn bộ effective policy để phát hiện rule broad allow che phủ rule deny hoặc rule mới không bao giờ được áp dụng. Xác minh cả security group, network ACL, route table, load balancer và host firewall.

## 6. Deny by default trong identity và IAM

Identity policy cần từ chối action không được cấp rõ ràng.

Nguyên tắc:

- Không cấp quyền chỉ dựa trên việc principal nằm trong network nội bộ.
- Tách human identity, workload identity và service identity.
- Cấp permission theo resource/action thay vì wildcard rộng.
- Dùng role theo nhiệm vụ và thời hạn.
- Hạn chế assume-role/delegation và cross-account trust.
- Tách quyền read, write, delete, export, admin và deploy.
- Yêu cầu MFA/step-up cho privileged action.
- Thu hồi quyền khi user, service hoặc tenant hết nhu cầu.

### 6.1. Policy evaluation

Hiểu rõ semantics của policy engine: explicit deny, explicit allow, implicit deny, inheritance, resource policy và organization-level guardrail. Một explicit allow ở policy này có thể bị explicit deny ở policy khác; thứ tự và precedence cần được kiểm tra theo nền tảng.

Không giả định mọi policy engine xử lý deny/allow giống nhau. Dùng test cases và policy simulator của nền tảng nếu có.

### 6.2. Wildcard và privilege expansion

Các pattern như `*`, `resource=*`, `principal=*` hoặc broad action group có thể mở rộng quyền ngoài ý định. Nếu cần wildcard, giới hạn theo resource prefix, condition, account, tenant hoặc tag; ghi lý do và owner.

### 6.3. Break-glass

Emergency access là exception có kiểm soát, không phải bypass vô thời hạn. Yêu cầu approval hoặc quy trình incident, MFA, thời hạn ngắn, audit độc lập và hậu kiểm. Credential break-glass cần lưu trữ an toàn và kiểm tra định kỳ.

## 7. Deny by default trong application và API

Route mới nên bị từ chối cho tới khi khai báo access class và policy.

Thiết kế:

- Router group protected yêu cầu authentication middleware.
- Public route được khai báo rõ trong allowlist.
- Route không có policy hoặc metadata không hợp lệ bị từ chối.
- Authorization kiểm tra action, object, field và tenant.
- Method không được hỗ trợ bị từ chối.
- Fallback route không được biến request lạ thành public handler.
- Internal API cũng yêu cầu workload identity và permission.
- Debug/admin endpoint có policy riêng.

Không chỉ kiểm tra login. Một principal đã xác thực vẫn cần quyền trên resource cụ thể.

### 7.1. Fail closed

Nếu authentication service, policy engine hoặc dependency cần thiết không khả dụng, route nhạy cảm không được tự động cho qua. Có thể trả lỗi tạm thời hoặc fallback đến một policy service dự phòng đã được xác minh. Không chuyển lỗi thành anonymous allow.

### 7.2. Public endpoint

Public endpoint cần có lý do rõ ràng, data scope tối thiểu, rate limit và owner. Health check công khai chỉ nên trả trạng thái cần thiết. Public không có nghĩa không cần input validation hoặc abuse control.

## 8. Deny by default trong data access

Data layer phải giới hạn record, field và operation theo principal đã xác minh.

Kiểm soát:

- Query có tenant predicate hoặc row-level security phù hợp.
- Object ID không thay thế ownership check.
- DTO/field allowlist cho update.
- Export và bulk operation có permission riêng.
- Cache key phân vùng theo tenant/principal/access scope.
- File/object storage chỉ cho phép identity và prefix cần thiết.
- Search query, aggregation và report enforce tenant filter server-side.
- Backup và restore có role riêng.

Không dùng UI filter hoặc client-supplied tenant ID làm ranh giới bảo mật. Data access cần được enforce ở server/database/storage.

## 9. Deny by default trong Kubernetes và container

Kubernetes có nhiều lớp policy:

- NetworkPolicy cho ingress/egress giữa pod.
- RBAC cho API resource/verb/namespace.
- Pod Security Standards/admission policy cho workload configuration.
- Service account và workload identity.
- Admission control cho image registry, signature, privilege và securityContext.
- Secret access và volume mount policy.

Biện pháp:

- Namespace không có traffic mặc định ngoài flow cần thiết khi CNI hỗ trợ NetworkPolicy.
- Service account riêng cho workload, tránh token automount nếu không cần.
- RBAC chỉ cấp verbs/resources cụ thể.
- Không cho mọi developer quyền `pods/exec`, `secrets`, `roles` hoặc `cluster-admin`.
- Chặn privileged container, hostPath, hostNetwork và hostPID ngoài exception.
- Chỉ cho phép image từ registry được duyệt và digest/signature phù hợp.
- Admission policy từ chối manifest thiếu security context bắt buộc.

Lưu ý: NetworkPolicy semantics phụ thuộc CNI và default behavior. Cần xác minh enforcement thực tế; policy object tồn tại không chứng minh traffic đã bị chặn.

## 10. Deny by default trong cloud resource

Cloud environment có nhiều control plane và resource policy.

Kiểm soát:

- Public access block cho storage/database/service khi không cần public.
- IAM permission boundary và organization policy.
- Security group/firewall mặc định chặn ingress/egress không cần.
- Private endpoint và service identity thay static key rộng.
- Resource policy chỉ tin principal/account cần thiết.
- KMS key policy giới hạn encrypt/decrypt/admin riêng.
- Secret manager policy giới hạn read và rotation.
- Cross-account trust có audience/condition và external ID khi phù hợp.
- Audit cho policy change và public exposure.

Không dựa vào một lớp “private” duy nhất. Public access có thể xuất hiện qua resource policy, CDN, signed URL, service endpoint hoặc role assumption.

## 11. Deny by default trong CI/CD và supply chain

Pipeline cần từ chối source, artifact và deployment không đáp ứng trust policy.

- Chỉ trigger privileged workflow từ protected branch/ref được phép.
- Fork/untrusted pull request không nhận secret hoặc write token.
- Runner chỉ có quyền cần thiết và được cô lập.
- Dependency/action/image phải đến từ source được duyệt và pin version/digest.
- Artifact cần provenance/signature theo policy.
- Deploy chỉ nhận artifact đã verify và environment approval phù hợp.
- Production credential chỉ cấp cho deploy identity được phép.
- Không cho developer hoặc build job tự ý assume production admin role.

Một workflow không có explicit allow condition cần bị chặn trước khi tiếp cận secret hoặc production environment.

## 12. Policy-as-code và rule design

Policy-as-code giúp review và test default-deny behavior trong version control.

Một policy rule nên mô tả:

- Subject/principal.
- Action/operation.
- Resource và scope.
- Context/condition.
- Decision mặc định.
- Owner, purpose và expiry nếu là exception.
- Test cases allow và deny.

Ví dụ logic khái quát:

```text
default decision = DENY

ALLOW only when:
  principal is an approved service identity
  AND action is "orders:read"
  AND resource.tenant_id matches verified tenant context
  AND environment is production
```

Đây là pseudocode minh họa, không phải syntax của một policy engine cụ thể. Cần kiểm tra semantics thực tế và bảo đảm default deny được áp dụng ở điểm enforcement.

### 12.1. Explicit deny và implicit deny

Implicit deny xảy ra khi không có allow rule phù hợp. Explicit deny là rule từ chối rõ ràng. Một số nền tảng cho explicit deny precedence cao hơn allow; nền tảng khác có semantics riêng. Ghi rõ precedence, inheritance và policy combination để tránh kết quả ngoài dự kiến.

### 12.2. Rule scope

Rule quá rộng làm mất ý nghĩa của default deny. Dùng resource tag/ARN/path cụ thể, namespace, tenant, action và condition. Tránh exception `allow all` để giải quyết một lỗi tích hợp hẹp.

## 13. Exception và allowlist

Một số flow cần quyền đặc biệt. Exception phải được kiểm soát và có thể thu hồi.

Exception record nên có:

- Owner và approver.
- Business/technical purpose.
- Principal, source, destination, action và resource.
- Environment/tenant scope.
- Control bù trừ.
- Ngày bắt đầu và expiry.
- Logging/monitoring yêu cầu.
- Kế hoạch loại bỏ hoặc review lại.

Nguyên tắc:

- Không tạo exception wildcard nếu có thể giới hạn.
- Không dùng shared credential không owner.
- Tự động hết hạn khi có thể.
- Review exception định kỳ.
- Ghi audit khi exception được tạo, sửa hoặc gia hạn.
- Từ chối request nếu exception đã hết hạn hoặc không xác định được owner.

## 14. Rollout an toàn và tránh gián đoạn

Chuyển sang default deny có thể làm gián đoạn dependency hợp lệ nếu inventory chưa đầy đủ.

Quy trình rollout:

1. Inventory flow và owner.
2. Thu thập telemetry hiện trạng trong khoảng thời gian đủ đại diện.
3. Tạo allowlist ban đầu từ dependency đã xác minh.
4. Chạy policy ở audit/shadow mode nếu nền tảng hỗ trợ.
5. So sánh denied candidate với business flow và xác nhận owner.
6. Triển khai canary theo service/namespace/account.
7. Theo dõi error, latency, queue backlog và business metric.
8. Mở rộng dần sau khi test pass.
9. Có rollback plan và người chịu trách nhiệm.
10. Chuyển sang enforcement đầy đủ và tiếp tục review exception.

Không để shadow mode trở thành trạng thái vĩnh viễn. Đặt deadline, metric và owner cho thời điểm bật enforcement.

## 15. Dependency discovery trước khi deny

Nguồn dữ liệu để tìm flow hợp lệ:

- Application trace và service map.
- Network flow log và firewall log.
- DNS query log và egress telemetry.
- API gateway/access log.
- IAM access analyzer hoặc policy simulation.
- Kubernetes service graph và CNI telemetry.
- Queue/topic producer-consumer inventory.
- CI/CD workflow, artifact registry và deployment record.
- Owner confirmation và architecture decision record.

Telemetry có thể không bao phủ flow hiếm, batch theo lịch, DR hoặc incident workflow. Kết hợp log với config/code và owner review; không tự động allow mọi flow từng được quan sát.

## 16. Failure mode và fail-open risk

Các tình huống cần kiểm tra:

- Policy service timeout khiến application bỏ qua authorization.
- Firewall/controller mất kết nối và giữ rule allow rộng.
- Empty allowlist bị diễn giải thành “allow all”.
- Policy parse error khiến rule không được load nhưng service vẫn chạy.
- Cache policy cũ tiếp tục được dùng sau revoke.
- Default route hoặc fallback handler bypass enforcement.
- NetworkPolicy không được CNI hỗ trợ hoặc selector sai.
- Emergency override không tự hết hạn.
- Rollback deploy khôi phục config debug/allow cũ.

Thiết kế fail closed cho thao tác nhạy cảm. Nếu availability yêu cầu degraded mode, định nghĩa rõ endpoint/action nào được phép và giới hạn dữ liệu/quyền; không dùng một fallback chung cho mọi route.

## 17. Deny by default và service discovery

Service discovery giúp workload tìm endpoint động nhưng không nên tự động cấp quyền giao tiếp.

- Registration trong service catalog không đồng nghĩa caller được phép gọi.
- DNS resolution không xác thực service identity.
- Service mesh cần authorization policy ngoài mTLS nếu cần kiểm soát operation.
- New service cần owner, identity và explicit communication rule.
- Endpoint thay đổi IP không được làm mất identity/policy binding.
- Stale service record cần expiry và cleanup.

## 18. Monitoring và audit

Theo dõi:

- Denied request theo source, destination, principal, action và reason.
- Tăng đột biến deny sau deploy hoặc policy change.
- Explicit allow mới, wildcard và exception được tạo/gia hạn.
- Public listener, route hoặc storage policy mới.
- IAM permission expansion và cross-account trust change.
- NetworkPolicy/firewall rule bị xóa hoặc chuyển sang allow rộng.
- Policy engine lỗi, fallback và stale cache use.
- Kubernetes exec/RBAC và admission policy violation.
- CI/CD deploy attempt từ source/artifact không được phép.

Log cần đủ context để điều tra nhưng không lưu token, secret hoặc payload nhạy cảm. Phân biệt denied request dự kiến với policy breakage bằng owner, route và release context.

## 19. Kiểm thử deny by default có kiểm soát

Kiểm thử cần xác định environment, policy layer, principal, source/destination, action và side effect. Dùng test identity và synthetic resource; tránh thay đổi firewall/IAM production ngoài change process.

Quy trình tham khảo:

1. **Xác nhận scope:** liệt kê network, IAM, API, database, cluster, cloud và CI/CD policy.
2. **Kiểm tra baseline:** xác định default action và precedence thực tế.
3. **Kiểm tra no-rule case:** request không có allow rule phải bị từ chối.
4. **Kiểm tra explicit allow:** flow được duyệt hoạt động đúng scope.
5. **Kiểm tra overbroad:** wildcard, source range rộng và action ngoài allowlist bị phát hiện.
6. **Kiểm tra identity:** principal sai hoặc thiếu permission bị từ chối.
7. **Kiểm tra resource/tenant:** quyền ở tenant A không cho phép truy cập tenant B.
8. **Kiểm tra fail closed:** policy service/agent lỗi trong test không làm request nhạy cảm được cho qua.
9. **Kiểm tra exception:** expiry, owner, approval và audit được enforcement.
10. **Kiểm tra rollback:** config rollback không mở lại rule đã bị thu hồi.
11. **Kiểm tra observability:** denied decision và reason code được ghi an toàn.
12. **Retest:** xác minh enforcement sau rollout ở mọi layer liên quan.

Không dùng lệnh phá hoại hoặc chặn toàn bộ production traffic để chứng minh default deny. Dùng canary service, test namespace, policy simulator và staged rollout.

## 20. Ghi nhận finding và ưu tiên xử lý

Một finding cần ghi policy layer, default action, principal, resource, action, exception, evidence, owner và tác động.

| Phát hiện | Tác động có thể có | Hướng xử lý |
|---|---|---|
| Default network allow | Service mới có thể nhận traffic ngoài ý muốn | Inbound/egress deny và allowlist flow |
| API route không có auth metadata | Route mới thành public | Router default protected và explicit public list |
| IAM wildcard | Privilege expansion và lateral movement | Scope action/resource và review role |
| Database query thiếu tenant scope | Cross-tenant data access | Server-side tenant context/RLS |
| Kubernetes namespace allow all | Pod pivot giữa workload | Default-deny NetworkPolicy và RBAC hẹp |
| Cache/policy outage fail open | Authorization bypass khi dependency lỗi | Fail closed hoặc fallback PDP được kiểm soát |
| Exception không expiry | Quyền tạm thời tồn tại vĩnh viễn | Owner, approval, TTL và auto-revoke |
| CI deploy từ untrusted ref | Artifact không tin cậy vào production | Protected ref, provenance và deploy gate |

Ưu tiên theo exposure, quyền, asset, tenant scope và khả năng pivot. Một allow rộng trên shared identity hoặc network control plane có thể ảnh hưởng nhiều service và cần xử lý sớm.

## 21. Ví dụ: default-deny cho một nền tảng SaaS

Một nền tảng SaaS có public API gateway, nhiều service trong Kubernetes, shared database và worker xử lý queue. Trước đây namespace mới mặc định có thể gọi nhiều service nội bộ; API route mới chỉ cần được đăng ký là có thể truy cập; một số service account có quyền rộng.

Nhóm triển khai:

- Router application mặc định yêu cầu authentication; public route được khai báo riêng.
- Service identity riêng cho từng workload; permission gắn với operation và resource.
- NetworkPolicy default-deny ingress/egress theo namespace, sau đó mở flow cần thiết.
- Database repository luôn nhận tenant context từ server và enforce tenant predicate.
- Queue producer/consumer có identity và topic permission riêng.
- CI/CD chỉ deploy artifact có provenance từ protected pipeline.
- Exception cho support/incident có ticket, approval, expiry và audit.
- Policy test kiểm tra no-rule case và explicit allow.
- Staged rollout theo namespace và theo dõi denied flow trước enforcement.

Trong rollout, nhóm phát hiện một worker cần DNS, queue và object storage nhưng allowlist ban đầu thiếu DNS egress. Họ xác nhận dependency qua flow log và owner, thêm rule hẹp rồi tiếp tục canary. Một service khác gọi database trực tiếp mà không qua repository tenant filter; nhóm sửa data access trước khi mở flow. Sau rollout, request không có rule bị từ chối và flow hợp lệ tiếp tục hoạt động.

## 22. Những hiểu lầm thường gặp

- **“Deny by default là chặn mọi thứ.”** Nó yêu cầu allow rõ ràng cho flow hợp lệ.
- **“Firewall deny là đủ.”** IAM, API, data và workload identity vẫn cần policy riêng.
- **“Internal traffic được tin.”** Workload nội bộ có thể bị compromise hoặc dùng sai quyền.
- **“Đã login thì được gọi mọi route.”** Authentication không thay authorization.
- **“Wildcard tiết kiệm thời gian.”** Wildcard làm tăng blast radius và khó audit.
- **“Không có log nghĩa không cần flow.”** Batch/DR/rare flow có thể không xuất hiện trong cửa sổ quan sát.
- **“Shadow mode có thể giữ mãi.”** Cần deadline và chuyển sang enforcement.
- **“Fail open giúp availability.”** Nó có thể biến outage thành authorization bypass.
- **“NetworkPolicy object nghĩa traffic đã bị chặn.”** Cần CNI enforcement và test runtime.
- **“Exception có thể để lại sau incident.”** Exception cần expiry và owner.
- **“Deny cache hoặc policy cache luôn mới.”** Cần invalidation/version và stale window.
- **“Default deny không cần monitoring.”** Denied flow giúp phát hiện dependency mới và policy breakage.

## 23. Checklist deny-by-default review

- [ ] Mỗi lớp có default action rõ ràng và được xác minh ở runtime chưa?
- [ ] Không có rule/route/role mới tự động được allow khi thiếu policy chưa?
- [ ] Inbound và outbound network flow có allowlist theo source/destination/port không?
- [ ] IAM/service identity có least privilege và không wildcard ngoài exception không?
- [ ] Application route mặc định protected; public route được khai báo riêng chưa?
- [ ] Object/field/tenant authorization được enforce ở data layer chưa?
- [ ] Storage, cache, queue, search và export có scope rõ không?
- [ ] Kubernetes NetworkPolicy, RBAC và admission control có default-deny phù hợp không?
- [ ] Cloud resource policy chặn public/cross-account access ngoài mục đích không?
- [ ] CI/CD từ chối untrusted source/artifact và yêu cầu provenance/approval không?
- [ ] Policy precedence, inheritance và explicit/implicit deny đã được hiểu rõ chưa?
- [ ] Exception có owner, reason, approval, scope, compensating control và expiry không?
- [ ] Policy rollout có inventory, shadow/audit mode, canary và rollback plan không?
- [ ] Fail closed được áp dụng cho thao tác nhạy cảm khi policy dependency lỗi không?
- [ ] Denied request, policy change và wildcard được audit/monitor không?
- [ ] Test bao phủ no-rule, explicit allow, wrong identity, cross-tenant và outage chưa?
- [ ] Drift detection phát hiện allow rule mới hoặc default action bị thay đổi không?

## Kết luận

Deny by default tạo trạng thái an toàn khi hệ thống chưa có đủ thông tin để cho phép một hành động. Nguyên tắc này cần được áp dụng xuyên suốt network, identity, API, data, cloud, container và CI/CD; mỗi allow rule phải có principal, action, resource, context và owner rõ ràng. Khi kết hợp least privilege, exception có thời hạn, rollout có kiểm soát, fail-closed behavior và monitoring, tổ chức có thể giảm đường truy cập ngoài ý muốn mà vẫn duy trì các luồng nghiệp vụ cần thiết.
