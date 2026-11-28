# Path mitigation

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích path mitigation và phân biệt giảm thiểu attack path với việc sửa một vulnerability đơn lẻ.
- Phân tích attack graph để xác định node, edge, precondition, target và đường thay thế.
- Ưu tiên breakpoint có thể cắt nhiều path hoặc giảm quyền và blast radius.
- Chọn preventive, containment, detective, response và resilience control phù hợp.
- Áp dụng least privilege, segmentation, egress control, isolation và data protection để hạn chế khả năng di chuyển của attacker.
- Thiết kế compensating control khi chưa thể sửa root cause.
- Đánh giá residual risk, control dependency và common-mode failure.
- Lập kế hoạch rollout, kiểm thử hiệu quả và theo dõi control drift.
- Đo lường mức giảm exposure, reachability, privilege và thời gian phát hiện.
- Duy trì mitigation trong suốt vòng đời hệ thống và cập nhật khi attack path thay đổi.

## 1. Path mitigation là gì?

**Path mitigation** là tập hợp biện pháp làm giảm khả năng attacker đi từ điểm khởi đầu tới mục tiêu thông qua một attack path. Biện pháp có thể loại bỏ một weakness, chặn một transition, thu hẹp quyền, cô lập tài sản, tăng khả năng phát hiện hoặc giảm hậu quả khi một bước vẫn xảy ra.

Một attack path thường đi qua nhiều asset và trust boundary. Vì vậy, mitigation cần nhìn vào toàn chuỗi. Ví dụ, nếu một public endpoint có thể gọi internal service bằng workload identity quá rộng, chỉ vá endpoint có thể chưa đủ nếu còn route khác hoặc credential đã bị lộ. Có thể cần đồng thời giới hạn destination, chặn egress, thu hẹp identity, kiểm tra authorization tại service đích và giám sát truy cập storage.

Path mitigation thuộc phạm vi **attack path** vì mục tiêu là giảm khả năng hoàn thành đường tấn công và tác động cuối cùng. Một biện pháp được coi là hiệu quả khi nó thay đổi điều kiện thực tế của path, được kiểm chứng và tiếp tục có hiệu lực sau thay đổi hệ thống.

### 1.1. Mitigation khác remediation

- **Remediation:** loại bỏ nguyên nhân gốc hoặc sửa weakness, chẳng hạn cập nhật thư viện dễ tổn thương hay sửa authorization logic.
- **Mitigation:** giảm khả năng khai thác hoặc tác động trong khi root cause chưa được xử lý đầy đủ, chẳng hạn giới hạn network route hoặc tắt feature.
- **Containment:** giới hạn phạm vi ảnh hưởng khi đã có dấu hiệu compromise.
- **Detection:** phát hiện hành vi hoặc điều kiện cho thấy path đang được sử dụng.
- **Recovery:** đưa hệ thống về trạng thái tin cậy sau sự cố.

Remediation thường là mục tiêu dài hạn. Mitigation có thể là bước tạm thời, lớp bảo vệ bổ sung hoặc biện pháp lâu dài để giảm blast radius.

### 1.2. Mitigation không chỉ là thêm một sản phẩm bảo mật

Firewall, WAF, EDR, CSPM hoặc SIEM chỉ có ích khi được cấu hình đúng cho edge cần bảo vệ. Path mitigation bắt đầu từ việc hiểu attacker cần điều kiện nào, sau đó chọn control có thể thay đổi điều kiện đó và kiểm tra kết quả.

### 1.3. Mục tiêu của mitigation

- Làm entry point khó tiếp cận hoặc ít chức năng hơn.
- Ngăn transition qua trust boundary.
- Giảm quyền của principal hoặc workload.
- Bảo vệ target ngay cả khi bước trước bị vượt qua.
- Phát hiện path sớm hơn và phản ứng nhanh hơn.
- Giảm số asset, tenant và dữ liệu có thể bị ảnh hưởng.
- Duy trì kiểm soát khi cấu hình, identity hoặc deployment thay đổi.

## 2. Từ attack path tới kế hoạch mitigation

Trước khi chọn biện pháp, cần có mô hình path đủ rõ để biết điều gì phải thay đổi.

### 2.1. Thành phần cần mô tả

- Entry condition và attacker capability.
- Node weakness, asset và principal.
- Edge/transition giữa các node.
- Trust boundary và quyền thay đổi tại mỗi bước.
- Preconditions cần đồng thời tồn tại.
- Target, data classification và business impact.
- Control hiện tại và evidence về hiệu lực.
- Alternative path và dependency chung.
- Owner, remediation deadline và residual risk.

### 2.2. Mẫu attack path

~~~text
External request
      |
      v
Public application
      |
      | weak input restriction
      v
Internal service
      |
      | broad workload identity
      v
Sensitive data store
      |
      v
Data disclosure
~~~

Mitigation có thể đặt tại public application, network boundary, service identity, data store hoặc monitoring. Không nên mặc định chỉ có một điểm sửa duy nhất.

### 2.3. Xác định phạm vi

Ghi rõ environment, tenant, region, version, route, principal và resource. Một mitigation áp dụng ở staging không chứng minh production đã được bảo vệ. Một rule cho một subnet không tự động bảo vệ workload ở subnet hoặc account khác.

### 2.4. Baseline trước khi sửa

Lưu cấu hình, permission, route, test result, telemetry và graph trước mitigation. Baseline giúp xác minh điều gì đã thay đổi và phát hiện việc control bị rollback hoặc drift.

## 3. Phân loại mitigation control

Một kế hoạch tốt thường kết hợp nhiều loại control.

| Loại control | Mục đích | Ví dụ |
|---|---|---|
| Preventive | Ngăn bước tấn công xảy ra | Authorization, validation, segmentation |
| Containment | Giới hạn phạm vi khi có compromise | Isolate workload, revoke token |
| Detective | Phát hiện transition bất thường | Identity/network/data access alert |
| Response | Dừng path và xử lý hậu quả | Disable route, quarantine data |
| Recovery/resilience | Khôi phục trạng thái tin cậy | Rebuild, restore, rotate secrets |
| Governance | Duy trì control theo thời gian | Owner, approval, expiry, review |

### 3.1. Preventive control

Đây thường là lớp ưu tiên vì nó ngăn attacker thực hiện bước tiếp theo. Cần đặt control tại đúng boundary và kiểm tra fail-closed behavior.

### 3.2. Detective control

Detection không ngăn được mọi bước đầu tiên nhưng giúp giảm dwell time. Cần có telemetry đủ để liên kết actor, workload, request, resource và outcome.

### 3.3. Containment và response

Khi path đã bắt đầu, tổ chức cần khả năng cô lập asset, thu hồi credential, chặn egress và bảo toàn evidence. Những thao tác này cần được chuẩn bị trước qua runbook và quyền vận hành rõ.

### 3.4. Resilience

Resilience giúp duy trì dịch vụ và phục hồi sau khi một control bị vượt qua. Backup, immutable artifact, restore test và credential rotation là các phần của khả năng phục hồi, không thay thế prevention.

## 4. Xác định breakpoint và cut set

Breakpoint là node hoặc edge mà khi được kiểm soát, path không còn đi tới target theo điều kiện đã mô hình hóa. Một cut set là tập control hoặc edge mà khi bị loại bỏ sẽ cắt các đường dẫn cần xem xét.

### 4.1. Single breakpoint

Nếu mọi path tới target đều đi qua một service identity, thu hẹp quyền của identity đó có thể giảm nhiều path cùng lúc. Nhưng cần xác minh không tồn tại identity hoặc route thay thế.

### 4.2. Multiple breakpoint

Một chain có thể có nhiều đường OR. Ví dụ target có thể bị truy cập qua API, queue worker hoặc admin tool. Khi đó cần nhiều breakpoint hoặc một control đặt tại destination để bảo vệ mọi đường.

### 4.3. Chọn breakpoint

Đánh giá:

- Số lượng path bị ảnh hưởng.
- Mức độ chắc chắn của control.
- Khả năng triển khai và rollback.
- Ảnh hưởng nghiệp vụ.
- Dependency và common-mode failure.
- Khả năng kiểm chứng.
- Residual risk sau khi áp dụng.

### 4.4. Không chỉ chọn điểm dễ sửa

Một rule đơn giản có thể ít tác động nhưng không làm giảm đáng kể rủi ro nếu attacker có đường thay thế. Ưu tiên control giảm được reachability hoặc privilege tới target, ngay cả khi cần phối hợp nhiều team.

## 5. Ưu tiên mitigation theo rủi ro

Không phải path nào cũng cần cùng tốc độ và mức đầu tư.

### 5.1. Yếu tố ưu tiên

- Entry có public exposure hay cần account hợp lệ.
- Exploit hoặc abuse đã được quan sát hay chưa.
- Có bao nhiêu precondition cần đồng thời tồn tại.
- Principal có quyền gì sau mỗi transition.
- Target chứa dữ liệu hoặc chức năng quan trọng tới đâu.
- Có bao nhiêu tenant, account và region bị ảnh hưởng.
- Control hiện tại có evidence hoạt động không.
- Có đường thay thế hoặc common-mode dependency không.
- Thời gian cần để triển khai mitigation và sửa root cause.

### 5.2. Bảng ưu tiên tham khảo

| Mức | Tình huống | Hướng xử lý |
|---|---|---|
| Khẩn cấp | Path có thể dẫn tới control plane hoặc dữ liệu nhạy cảm, exploit đang diễn ra | Cô lập/chặn ngay, revoke credential, incident response |
| Cao | Public entry, privilege rộng và target quan trọng | Mitigation ngắn hạn, owner và deadline cụ thể |
| Trung bình | Path cần nhiều điều kiện hoặc có control đáng tin cậy | Tăng kiểm soát, lên lịch remediation và theo dõi |
| Theo dõi | Path chưa được chứng minh hoặc target có exposure thấp | Thu thập evidence, xử lý uncertainty và review lại |

Bảng là hướng dẫn. Risk policy, legal requirement và incident evidence của tổ chức quyết định SLA cụ thể.

### 5.3. Không cộng điểm cơ học

Không cộng CVSS của nhiều weakness để ra một score path. Dùng CVSS, EPSS, KEV, exposure và business impact như tín hiệu đầu vào, sau đó mô tả quan hệ nhân quả và giả định.

### 5.4. Owner và deadline

Mỗi mitigation cần một owner có quyền thay đổi control, một risk owner chấp nhận residual risk và deadline. Nếu nhiều team cùng sở hữu node/edge, chỉ định người điều phối end-to-end.

## 6. Giảm exposure tại entry point

Giảm khả năng attacker tiếp cận path là một breakpoint quan trọng.

### 6.1. Thu hẹp public surface

- Tắt route, port, listener và feature không cần.
- Đặt management endpoint sau private gateway hoặc trusted access path.
- Giới hạn method, content type và operation.
- Xác thực mạnh cho API và webhook.
- Loại bỏ debug endpoint và test interface khỏi production.
- Giảm thông tin lộ trong error và banner.

### 6.2. Input control

Dùng schema validation, allowlist, canonicalization và business validation phía server. Đặt size, depth, timeout và rate limit phù hợp. Kiểm tra dữ liệu ở sink theo context; validation tại gateway không thay thế consumer validation.

### 6.3. Abuse protection

Rate limit theo principal, tenant, action và resource. Dùng quota, concurrency limit và idempotency cho batch hoặc operation có side effect. Tránh chỉ dựa vào IP nếu nhiều user dùng chung proxy.

### 6.4. Khi không thể tắt entry point

Giới hạn route theo network, identity, scope, feature flag và thời gian. Có alert cho usage bất thường và kế hoạch loại bỏ entry khi chức năng không còn cần.

## 7. Identity và least privilege

Giảm quyền hiệu lực thường làm giảm đáng kể tác động của một path.

### 7.1. Workload identity riêng

Tách identity theo service, environment và job type. Không dùng shared administrator credential hoặc role tổng quát cho mọi workload.

### 7.2. Scope theo resource và action

Giới hạn read, write, export, decrypt, assume-role và administer riêng biệt. Dùng resource-level policy, tenant scope và condition theo môi trường.

### 7.3. Token lifetime và audience

Dùng token ngắn hạn, audience cụ thể và issuer được xác minh. Không chuyển tiếp token nguyên bản tới mọi downstream. Khi cần delegated access, giới hạn scope và giữ actor context.

### 7.4. Credential hygiene

Không để secret trong source, log, image, environment hoặc file tạm ngoài policy. Dùng secret manager, rotation và revoke. Khi có dấu hiệu lộ credential, xác định mọi consumer và session liên quan.

### 7.5. Revalidate ở destination

Destination phải kiểm tra principal, action và resource. Không chỉ tin rằng source đã authorize. Policy có thể thay đổi giữa lúc job được tạo và lúc worker thực thi.

## 8. Segmentation và egress control

Network control có thể cắt các edge giữa public, application, data và management zone.

### 8.1. Segmentation theo chức năng

Tách ingress, application, data, build, management và integration zone. Chỉ mở kết nối cần thiết theo source, destination, protocol và port.

### 8.2. Egress allowlist

Hạn chế outbound destination theo service. Chặn metadata endpoint, control plane hoặc private range không cần thiết. Kiểm tra DNS, redirect, proxy và alternate interface.

### 8.3. East-west policy

Service-to-service traffic cần authentication và authorization, kể cả trong cluster/VPC. Dùng mTLS hoặc workload identity khi phù hợp và áp dụng policy theo workload.

### 8.4. Private endpoint

Dùng private endpoint/private link khi giảm được exposure và có ownership rõ. Kiểm tra route, DNS và resource policy để không tạo đường truy cập rộng ngoài dự kiến.

### 8.5. Xác minh đường thay thế

Sau khi thêm firewall hoặc egress rule, kiểm tra proxy, NAT, peering, service mesh, legacy subnet và secondary interface. Một rule chặn một route không chứng minh toàn bộ path đã bị cắt.

## 9. Bảo vệ data flow và trust boundary

Dữ liệu có thể tiếp tục đi qua nhiều service sau khi entry point được bảo vệ.

### 9.1. Giữ provenance

Ghi source, producer identity, event ID, tenant context, schema version và transformation. Metadata quan trọng cần được tạo bởi thành phần tin cậy hoặc được bảo vệ integrity.

### 9.2. Authorization xuyên boundary

Kiểm tra quyền ở source và destination. Không để service trung gian dùng quyền rộng thay caller. Tenant context phải được xác minh bằng identity hoặc mapping server-side.

### 9.3. Data minimization

Chỉ truyền field cần thiết. Mask/tokenize dữ liệu khi destination không cần giá trị gốc. Không export toàn bộ record chỉ vì endpoint hỗ trợ.

### 9.4. Integrity và replay

Dùng signature/MAC hoặc cơ chế integrity phù hợp. Áp dụng event ID, nonce, timestamp và idempotency để hạn chế replay và duplicate. Không giả định broker delivery guarantee bảo đảm exactly-once end-to-end.

### 9.5. Bảo vệ sink

Parameterized query, path containment, output encoding, SSRF egress policy và parser isolation cần đặt tại nơi dữ liệu được sử dụng. Không coi việc dữ liệu đã qua gateway là đủ.

## 10. Cô lập workload và giảm blast radius

Khi một node bị compromise, isolation giúp attacker không dùng workload đó làm bàn đạp.

### 10.1. Runtime isolation

- Chạy non-root khi phù hợp.
- Giới hạn CPU, memory, process và filesystem.
- Drop capability không cần.
- Tránh privileged mode và host socket.
- Dùng image/artifact đã xác minh.
- Tách worker xử lý input không tin cậy khỏi service có quyền cao.

### 10.2. Network isolation

Hạn chế workload chỉ kết nối tới downstream cần thiết. Không cho parser hoặc import worker truy cập management network nếu không cần.

### 10.3. Data isolation

Tách tenant, storage prefix, key và access policy. Tránh shared worker identity có thể đọc mọi tenant. Kiểm tra cả cache, temporary file và backup.

### 10.4. Failure domain

Một workload hoặc control plane bị compromise không nên ảnh hưởng toàn bộ cluster/account. Tách admin plane, signing key, backup và recovery credential theo failure domain.

## 11. Bảo vệ control plane và cloud permission

Control plane thường có quyền thay đổi resource, identity và network policy.

### 11.1. Management access

Đặt management API sau private access path, MFA/step-up và role riêng. Tắt route quản trị không cần thiết và giới hạn nguồn truy cập.

### 11.2. Cloud role

Giảm quyền theo resource, action và condition. Tránh wildcard resource/action nếu không có lý do được phê duyệt. Tách role đọc, ghi, deploy và security administration.

### 11.3. Trust relationship

Kiểm tra role assumption, federation, service principal và cross-account trust. Giới hạn subject, audience, external ID hoặc condition tương ứng với nền tảng.

### 11.4. Change protection

Các thay đổi IAM, network, key và policy cần approval, audit và drift detection. Dùng policy-as-code và protected deployment pipeline khi phù hợp.

### 11.5. Emergency access

Break-glass cần identity riêng, MFA, expiry, scope hẹp, alert và post-review. Không để emergency role trở thành credential vận hành thường xuyên.

## 12. Bảo vệ secret, key và session

Secret thường là mắt xích giúp attacker chuyển từ một asset sang identity khác.

### 12.1. Secret storage

Dùng secret manager hoặc KMS phù hợp. Hạn chế ai có thể đọc secret và từ workload nào. Không đặt secret trong image, repository, ticket hoặc log.

### 12.2. Key separation

Tách key theo môi trường, tenant và mục đích khi phù hợp. Giới hạn quyền decrypt và audit decrypt event. Key signing hoặc root trust cần failure domain riêng.

### 12.3. Rotation và revocation

Có quy trình rotate key/token và xác định consumer. Revoke token cũ, session và credential bị ảnh hưởng. Xác minh cache hoặc replica không còn chấp nhận credential cũ.

### 12.4. Session protection

MFA, session lifetime, reauthentication và device/context signal có thể giảm nguy cơ sử dụng session bị đánh cắp. Không để session admin tồn tại lâu hơn nhu cầu.

### 12.5. Credential exposure response

Khi phát hiện secret bị lộ, xác định scope, principal, permission và thời gian có thể bị truy cập. Rotate/revoke trước khi chỉ xóa file hoặc log chứa secret.

## 13. Mitigation cho vulnerability và dependency chain

Một attack path có thể bắt đầu từ component dễ tổn thương rồi chuyển sang quyền hoặc tài sản khác.

### 13.1. Patch và upgrade

Ưu tiên phiên bản đã vá, rebuild artifact và redeploy. Xác minh image digest hoặc package thực tế đang chạy đã được thay thế.

### 13.2. Temporary mitigation

Nếu chưa thể vá, có thể tắt feature, hạn chế input, giới hạn route, isolate process hoặc block network path. Ghi rõ điều kiện mitigation bao phủ và phần còn lại.

### 13.3. Dependency isolation

Tách parser, plugin hoặc native component dễ tổn thương vào worker có quyền tối thiểu. Giới hạn file, network và secret mà process có thể truy cập.

### 13.4. Vulnerability intelligence

Theo dõi CVE, vendor advisory, KEV và exploit evidence. Khi exploit status thay đổi, đánh giá lại path và deadline. Không chỉ dựa vào điểm CVSS của node.

### 13.5. Verify runtime

Scan source hoặc build artifact chưa đủ. Đối chiếu digest và runtime inventory để chắc chắn deployment thực sự chạy bản đã sửa.

## 14. Detective control và correlation

Detection cần nhận ra nhiều sự kiện riêng lẻ đang tạo thành một chuỗi.

### 14.1. Telemetry tối thiểu

- Actor và workload identity.
- Request, trace, job và correlation ID.
- Source/destination asset.
- Action, resource, tenant và result.
- Network egress và DNS destination.
- Token exchange, assume-role và secret access.
- Data export, decrypt và permission change.
- Configuration change và control decision.

### 14.2. Behavioral baseline

Xây baseline theo service, principal, tenant và thời gian. Một service thường chỉ đọc một bucket nhưng đột nhiên truy cập nhiều bucket có thể là dấu hiệu chain đang tiến triển.

### 14.3. Alert theo transition

Alert khi có privilege change, network pivot, cross-tenant access, unusual data export hoặc chuỗi denied request tiếp theo là thành công. Correlate sự kiện xuyên service thay vì chỉ alert từng event.

### 14.4. Detection không thay prevention

Một alert tốt có thể giúp phát hiện sớm nhưng không bảo đảm ngăn side effect. Với action nguy hiểm, cần preventive control và fail-closed behavior.

## 15. Containment và response readiness

Mitigation cần chuẩn bị cách dừng chain nếu prevention thất bại.

### 15.1. Containment action

- Disable route hoặc feature.
- Revoke token, session và workload credential.
- Block egress hoặc isolate workload.
- Tắt queue consumer hoặc pause job.
- Quarantine file, message hoặc dataset.
- Thu hẹp IAM/resource policy.
- Disable trust relationship hoặc integration.

### 15.2. Quyền và approval

Xác định ai có quyền thực hiện từng hành động, điều kiện khẩn cấp và cách audit. Không để incident responder cần chờ nhiều ngày mới có thể revoke credential bị compromise.

### 15.3. Evidence preservation

Giữ log, trace, snapshot, image digest, policy version và audit trail. Không xóa queue hoặc artifact trước khi lưu evidence cần thiết.

### 15.4. Recovery

Rebuild từ source đáng tin, rotate credential, restore dữ liệu, xác minh policy và kiểm tra alternative path. Chỉ mở lại route khi control đã được test.

## 16. Compensating control và residual risk

Khi root cause chưa thể sửa ngay, compensating control giúp giảm rủi ro tạm thời.

### 16.1. Yêu cầu của compensating control

- Giảm một precondition hoặc edge cụ thể.
- Có evidence cho thấy control hoạt động.
- Có owner vận hành và giám sát.
- Không phụ thuộc cùng failure mode với control bị thiếu.
- Có scope, environment và thời hạn rõ.
- Có kế hoạch remediation lâu dài.

### 16.2. Ví dụ

Nếu chưa thể nâng parser dễ tổn thương, có thể tạm tắt format không cần, giới hạn uploader, quarantine file, chạy parser trong sandbox không có egress và giới hạn CPU/memory. Các biện pháp này giảm khả năng và tác động nhưng không loại bỏ lỗi trong parser.

### 16.3. Exception

Exception cần risk owner, approver, rationale, evidence, compensating control, expiry và review date. Exception cho một service hoặc image digest không tự áp dụng cho mọi deployment.

### 16.4. Residual risk

Ghi rõ path nào còn khả thi, điều kiện nào vẫn tồn tại, tác động còn lại và thời điểm đánh giá lại. Không đánh dấu risk closed chỉ vì một control mới đã được bật.

## 17. Control dependency và common-mode failure

Nhiều lớp mitigation có thể dựa vào cùng một nền tảng. Nếu dependency chung thất bại, nhiều control có thể mất tác dụng cùng lúc.

### 17.1. Ví dụ common-mode

- Gateway và application cùng tin một identity provider bị compromise.
- Firewall và service mesh policy cùng phụ thuộc một control plane.
- Nhiều workload dùng chung service account.
- Log và alert cùng phụ thuộc một pipeline có quyền sửa/xóa.
- Nhiều region dùng chung signing key hoặc recovery credential.

### 17.2. Đánh giá độc lập

Xác định failure domain, quyền quản trị và nguồn evidence của từng control. Dùng control độc lập ở boundary quan trọng khi phù hợp.

### 17.3. Fallback behavior

Khi policy service, identity provider hoặc logging pipeline unavailable, xác định hành vi. Với action đặc quyền hoặc dữ liệu nhạy cảm, ưu tiên fail closed hoặc pending thay vì cho phép mặc định.

### 17.4. Kiểm tra control drift

Theo dõi thay đổi rule, role, exception, route và feature flag. Kiểm tra periodic để bảo đảm mitigation không bị vô hiệu hóa bởi thay đổi ngoài quy trình.

## 18. Rollout và quản lý thay đổi

Mitigation có thể gây gián đoạn nếu không đánh giá dependency và hành vi hợp lệ.

### 18.1. Lập kế hoạch rollout

- Xác định owner và service consumer.
- Ghi baseline và expected behavior.
- Chọn test environment và canary scope.
- Xác định metric success/failure.
- Chuẩn bị rollback và incident contact.
- Xác định thời điểm và change window.

### 18.2. Canary và staged rollout

Triển khai control theo nhóm nhỏ khi có thể. Quan sát denied request, error rate, latency và business workflow. Mở rộng khi kết quả phù hợp.

### 18.3. Rollback có kiểm soát

Rollback không được vô tình mở lại attack path. Nếu cần tạm rollback, giới hạn thời gian, scope và compensating control; có approval và alert.

### 18.4. Change record

Ghi control version, policy diff, approver, timestamp, test result và asset bị ảnh hưởng. Liên kết change với chain ID để phục vụ retest.

## 19. Đo lường hiệu quả mitigation

Một control được cấu hình không đồng nghĩa path đã được giảm.

### 19.1. Chỉ số kỹ thuật

- Số path còn reachable tới target.
- Số edge đã bị cắt hoặc giới hạn.
- Số principal có quyền rộng được thu hẹp.
- Số route/port/destination không cần đã đóng.
- Số asset và tenant trong blast radius.
- Coverage của log, trace và alert.
- Thời gian phát hiện và revoke credential.
- Tỷ lệ workload đã chạy artifact được vá.

### 19.2. Chỉ số vận hành

- Thời gian từ finding tới mitigation.
- Thời gian từ mitigation tới remediation.
- Exception còn hiệu lực và exception quá hạn.
- Tỷ lệ mitigation được retest đúng hạn.
- Số lần control bị drift hoặc rollback.
- Tác động tới availability và lỗi nghiệp vụ.

### 19.3. Evidence-based closure

Đóng mitigation task khi có test result, policy/configuration evidence, runtime verification và owner confirmation phù hợp. PR đã merge hoặc rule đã tạo chưa đủ để chứng minh control có hiệu lực.

### 19.4. Reassess theo thời gian

Reassess khi asset, identity, route, data flow, vulnerability intelligence hoặc threat landscape thay đổi. Attack graph phải phản ánh trạng thái hiện tại.

## 20. Kiểm thử path mitigation có phạm vi

Kiểm thử cần xác định chain, breakpoint, asset, identity, environment, target và giới hạn tác động. Dùng account/resource thử nghiệm; không di chuyển ngang hoặc truy cập dữ liệu thật ngoài phạm vi phê duyệt.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Entry | Gọi route đã giới hạn từ nguồn ngoài scope | Bị từ chối |
| Identity | Workload dùng token sai audience | Destination từ chối |
| Privilege | Service account chỉ có scope cần thiết | Không truy cập resource ngoài scope |
| Network | Egress tới destination không được phép | Bị chặn và ghi nhận |
| Segmentation | Workload thử kết nối zone khác | Chỉ flow được phép hoạt động |
| Data | Tenant context thay đổi qua intermediary | Destination từ chối |
| Parser | Input thử nghiệm bất thường | Sandbox/limit giữ an toàn |
| Secret | Credential thử nghiệm bị revoke | Consumer không còn chấp nhận |
| Alternative path | Gọi qua alias, proxy hoặc legacy route | Không bypass control |
| Detection | Tạo chuỗi event thử nghiệm | Alert/correlation hoạt động |
| Containment | Isolate workload test | Các kết nối ngoài scope bị chặn |
| Recovery | Deploy artifact đã vá | Runtime digest được xác minh |
| Drift | Thay policy ngoài baseline | Drift detection cảnh báo |
| Availability | Control được bật trong canary | Business flow hợp lệ vẫn hoạt động |

### 20.1. Retest sau remediation

- Kiểm tra path ban đầu không còn reachable.
- Tìm alternative path và shared credential.
- Xác minh target policy không còn quyền dư.
- Kiểm tra log/alert và response action.
- Xác minh mitigation tồn tại ở mọi environment liên quan.
- Ghi residual risk và ngày review tiếp theo.

### 20.2. Khi nào cần kiểm thử lại?

Khi thay route, role, service account, network, parser, dependency, storage policy, gateway, feature flag, cloud account, tenant model hoặc incident response workflow.

## 21. Ví dụ: giảm thiểu chain từ public API tới storage

Một ứng dụng cung cấp chức năng fetch URL. Workload có quyền đọc object storage để lấy tài liệu nội bộ.

### 21.1. Path ban đầu

~~~text
Public API
   |
   v
URL fetch không giới hạn destination
   |
   v
Internal metadata/network
   |
   v
Workload credential
   |
   v
IAM role quá rộng
   |
   v
Sensitive storage
~~~

### 21.2. Mitigation theo lớp

1. Allowlist destination, scheme và port; kiểm tra redirect và DNS resolution.
2. Chặn workload truy cập metadata endpoint nếu không cần.
3. Cấp workload identity riêng với scope hẹp.
4. Giới hạn IAM theo bucket, prefix và action.
5. Tách storage nhạy cảm khỏi network zone của application.
6. Yêu cầu authorization ở storage/data service.
7. Correlate API request, egress, identity và data access.
8. Tạo alert khi workload truy cập destination hoặc object ngoài baseline.

### 21.3. Xác minh

Dùng test destination và test identity. Kiểm tra endpoint không fetch host ngoài allowlist, workload không truy cập metadata ngoài policy, role không đọc object ngoài scope và storage audit ghi đúng principal. Kiểm tra proxy hoặc worker thay thế không tạo path khác.

### 21.4. Residual risk

Nếu ứng dụng vẫn cần fetch nội dung bên ngoài, rủi ro từ DNS rebinding, redirect hoặc parser vẫn cần được theo dõi. Mitigation giảm path đã mô hình hóa nhưng không chứng minh mọi URL hoặc mọi lỗi parser đều an toàn.

## 22. Sai lầm thường gặp

- **Chỉ sửa node đầu tiên:** attacker có thể dùng route hoặc credential khác.
- **Chỉ thêm WAF:** không xử lý quyền rộng hoặc network pivot phía sau.
- **Chỉ thêm firewall:** không ngăn confused deputy hoặc authorization sai trong service.
- **Dùng một service account chung:** một workload bị compromise có thể ảnh hưởng nhiều hệ thống.
- **Không xác minh alternative path:** path vẫn tồn tại qua proxy, legacy API hoặc queue.
- **Coi mitigation là remediation:** root cause và vulnerability có thể vẫn còn.
- **Không có expiry cho control tạm thời:** exception và rule khẩn cấp tồn tại vô thời hạn.
- **Không đo hiệu quả:** không biết reachability hoặc blast radius có giảm không.
- **Dựa vào cấu hình mà không test:** policy có thể không được áp dụng ở runtime.
- **Bỏ qua common-mode failure:** nhiều lớp control có thể cùng phụ thuộc một identity/control plane.
- **Không giữ evidence:** khó chứng minh mitigation có hiệu lực và khó điều tra.
- **Rollback mở lại path:** thay đổi vận hành có thể vô tình phục hồi đường tấn công.
- **Không cập nhật attack graph:** assessment nhanh chóng lỗi thời.
- **Đóng task khi PR merge:** artifact hoặc workload production có thể vẫn chưa cập nhật.

## 23. Checklist rà soát Path mitigation

- [ ] Attack path có entry, node, edge, precondition, target và impact rõ.
- [ ] Evidence và confidence của từng edge được ghi.
- [ ] Alternative path và AND/OR condition được xem xét.
- [ ] Breakpoint được chọn dựa trên path coverage và blast radius.
- [ ] Mitigation được phân loại preventive, detective, containment, response hoặc resilience.
- [ ] Entry point được thu hẹp theo route, method, identity và rate.
- [ ] Workload identity, token scope, audience và lifetime được giới hạn.
- [ ] Authorization kiểm tra action/resource/tenant ở destination.
- [ ] Network segmentation và egress allowlist được xác minh.
- [ ] Parser, worker và workload được cô lập với resource limit.
- [ ] Secret, key, session và credential có rotation/revocation plan.
- [ ] Data flow có provenance, minimization, encryption và integrity.
- [ ] Backup, cache, queue và temporary copy được bảo vệ.
- [ ] Control dependency và common-mode failure được đánh giá.
- [ ] Compensating control có owner, evidence, scope và expiry.
- [ ] Residual risk được ghi và risk owner chấp nhận.
- [ ] Rollout có canary, metric, rollback và change record.
- [ ] Detection liên kết identity, network, request và data access.
- [ ] Runbook có revoke, isolate, block, preserve evidence và recover.
- [ ] Kiểm thử breakpoint và alternative path trong phạm vi được phép.
- [ ] Runtime artifact/configuration được xác minh sau remediation.
- [ ] Mitigation được retest sau thay đổi và theo lịch.
- [ ] Attack graph, owner, deadline và evidence được cập nhật.

## Kết luận

Path mitigation làm giảm khả năng attacker hoàn thành một đường tấn công bằng cách cắt transition, thu hẹp quyền, cô lập tài sản, bảo vệ target và tăng khả năng phát hiện/ứng phó. Lựa chọn control cần dựa trên attack graph, precondition, alternative path, blast radius và evidence, không dựa riêng vào mức severity của từng finding. Mitigation tạm thời phải có owner, scope, compensating control và expiry; remediation lâu dài cần được theo dõi tới khi artifact và runtime thực sự được cập nhật. Sau rollout, kiểm thử breakpoint, tìm đường thay thế, đo residual risk và theo dõi drift để bảo đảm path vẫn bị kiểm soát khi hệ thống thay đổi.

