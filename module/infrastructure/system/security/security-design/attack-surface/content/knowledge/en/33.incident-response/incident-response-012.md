# Post-incident attack surface review

Post-incident attack surface review là hoạt động rà soát lại bề mặt tấn công sau khi một sự cố bảo mật đã được phát hiện, kiểm soát và xử lý ở mức cần thiết. Mục tiêu là xác định những tài sản, điểm vào, luồng dữ liệu, danh tính, ranh giới tin cậy và quan hệ phụ thuộc đã góp phần tạo điều kiện cho sự cố; tìm các đường tấn công tương tự còn tồn tại; và chuyển bài học từ sự cố thành thay đổi có thể kiểm chứng trong thiết kế, vận hành và giám sát.

Một sự cố thường chỉ bộc lộ một phần của vấn đề. Log có thể cho thấy attacker đã đi vào qua một API, nhưng nguyên nhân sâu hơn có thể là endpoint cũ không có owner, service account có quyền quá rộng, secret dùng chung, đường truy cập trực tiếp bỏ qua gateway hoặc hệ thống monitoring không phát hiện thay đổi DNS. Nếu chỉ vá điểm khai thác đầu tiên, các đường tấn công có cùng điều kiện vẫn có thể tồn tại.

Rà soát sau sự cố cần kết hợp bằng chứng kỹ thuật, timeline, inventory tài sản, sơ đồ luồng dữ liệu, quan hệ danh tính và thay đổi cấu hình. Kết quả cần chỉ ra điều gì đã xảy ra, vì sao các kiểm soát không ngăn hoặc phát hiện kịp thời, những bề mặt nào còn phơi lộ, ai chịu trách nhiệm và cách xác minh biện pháp cải thiện. Hoạt động này tập trung vào hệ thống và điều kiện tạo ra rủi ro, không quy lỗi cá nhân.

Bài học trình bày cách xác định phạm vi, bảo toàn evidence, dựng lại attack path, rà soát toàn bộ bề mặt liên quan, đánh giá kiểm soát, ưu tiên remediation, cập nhật inventory và xác minh thay đổi sau sự cố.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích mục đích và thời điểm thực hiện post-incident attack surface review.
- Phân biệt incident response, root cause analysis, lessons learned và attack surface review.
- Xác định phạm vi tài sản, danh tính, điểm vào, luồng dữ liệu và phụ thuộc liên quan đến sự cố.
- Dựng lại timeline và attack path từ evidence đã được bảo toàn.
- Phân tích nguyên nhân trực tiếp, điều kiện góp phần và kiểm soát bị thiếu hoặc bị bypass.
- Tìm các tài sản và đường tấn công tương tự có thể chưa bị phát hiện.
- Đánh giá thay đổi về cloud, network, API, identity, endpoint, vendor và software supply chain.
- Chuyển phát hiện thành remediation có owner, ưu tiên, thời hạn và tiêu chí xác minh.
- Cập nhật inventory, data flow, trust boundary, threat model và detection coverage.
- Đo lường việc hoàn thành hành động sau sự cố và kiểm tra nguy cơ tái diễn.

## 1. Post-incident attack surface review là gì?

Post-incident attack surface review là một cuộc rà soát có cấu trúc sau sự cố nhằm hiểu bề mặt tấn công đã cho phép sự cố xảy ra, mở rộng hoặc kéo dài như thế nào. Phạm vi không dừng ở máy chủ hay endpoint trực tiếp bị khai thác. Nó xem xét các tài sản và quan hệ có thể tạo điều kiện cho attacker đi vào, nâng quyền, di chuyển ngang, truy cập dữ liệu, duy trì hiện diện hoặc quay lại.

Một cuộc rà soát tốt trả lời các câu hỏi:

1. Tài sản nào bị tác động, được sử dụng làm điểm vào hoặc nằm trên đường tấn công?
2. Điểm vào nào có thể tiếp cận từ Internet, mạng nội bộ, đối tác hoặc workload khác?
3. Danh tính và credential nào đã được sử dụng, bị lộ hoặc bị lạm dụng?
4. Dữ liệu nào đã đi qua những ranh giới tin cậy nào?
5. Kiểm soát nào đã ngăn chặn, phát hiện, giới hạn hoặc thất bại?
6. Có tài sản hoặc đường tấn công tương tự nào chưa được kiểm tra?
7. Thay đổi nào cần thực hiện để giảm bề mặt tấn công và ngăn tái diễn?
8. Bằng chứng nào sẽ chứng minh các thay đổi đã có hiệu lực?

Review có thể được thực hiện sau khi containment và các hành động cấp thiết đã ổn định. Với sự cố kéo dài hoặc có nhiều hệ thống liên quan, có thể chia thành các đợt: rà soát nhanh để xử lý exposure đang tồn tại, sau đó phân tích sâu hơn khi evidence và phạm vi đã rõ.

## 2. Phân biệt incident response và attack surface review

Incident response tập trung phát hiện, phân tích, containment, eradication, recovery và điều phối xử lý sự cố. Attack surface review dùng kết quả của quá trình đó để xác định những điều kiện trong hệ thống đã tạo ra hoặc khuếch đại rủi ro và những bề mặt tương tự cần được kiểm tra.

| Hoạt động | Câu hỏi trọng tâm | Đầu ra |
|---|---|---|
| Incident response | Sự cố đang diễn ra thế nào và cần kiểm soát ra sao? | Timeline, containment, eradication, recovery và incident record. |
| Root cause analysis | Điều kiện gốc nào dẫn đến sự cố? | Root cause, contributing factors và causal evidence. |
| Lessons learned | Tổ chức cần cải thiện điều gì? | Bài học, quyết định và action items. |
| Attack surface review | Những tài sản, điểm vào, luồng và quan hệ nào tạo ra hoặc còn duy trì đường tấn công? | Asset delta, attack path, control gap, remediation và verification plan. |
| Retest | Biện pháp đã giảm hoặc loại bỏ exposure chưa? | Evidence xác minh và trạng thái finding. |

Các hoạt động có thể chia sẻ evidence và người tham gia, nhưng không nên nhầm lẫn mục tiêu. Một sự cố có thể đã được containment mà attack surface vẫn còn tồn tại. Ngược lại, một số remediation cần được lên kế hoạch sau khi điều tra hoàn tất để tránh làm mất bằng chứng hoặc gây gián đoạn hệ thống.

## 3. Nguyên tắc thực hiện review

Rà soát sau sự cố cần tuân theo các nguyên tắc:

- **Evidence first:** kết luận dựa trên bằng chứng có nguồn gốc, thời gian và giới hạn rõ ràng.
- **System focused:** phân tích điều kiện kỹ thuật, quy trình và kiểm soát thay vì quy lỗi cá nhân.
- **Scope aware:** ghi rõ tài sản và thời gian đã kiểm tra, phần nào chưa đủ dữ liệu.
- **Least disruption:** ưu tiên thu thập read-only và phối hợp thay đổi theo quy trình.
- **Traceability:** mỗi finding có liên kết với evidence, owner, action và tiêu chí xác minh.
- **Risk based:** ưu tiên đường tấn công có tác động lớn và khả năng tái diễn cao.
- **No premature closure:** không coi một bản vá đơn lẻ là hoàn tất nếu đường tấn công tương tự còn tồn tại.
- **Continuous update:** cập nhật inventory, sơ đồ và threat model sau khi có bằng chứng mới.

Một review có thể kết luận rằng một số giả thuyết ban đầu không được evidence hỗ trợ. Ghi rõ điều đó giúp tránh biến suy đoán thành sự thật trong báo cáo và các hành động tiếp theo.

## 4. Xác định thời điểm và phạm vi

Bắt đầu review khi các hoạt động khẩn cấp đã đủ ổn định để nhóm có thể phân tích mà không cản trở containment. Không cần chờ mọi công việc phục hồi hoàn tất mới lập danh sách exposure cần xử lý.

Phạm vi nên dựa trên:

- Incident scope và thời gian xảy ra.
- Tài sản trực tiếp bị xâm nhập hoặc thay đổi.
- Tài sản liên quan qua identity, network, API, data flow và dependency.
- Tài khoản, token, certificate, key và service identity có thể bị ảnh hưởng.
- Dịch vụ cloud, container, endpoint, database, storage và SaaS liên quan.
- Vendor, managed service, CI/CD và software supply chain.
- Môi trường production, staging, development và disaster recovery có quan hệ với sự cố.
- Các bản sao, replica, image, backup hoặc template có thể tái tạo trạng thái dễ bị tổn thương.

Phạm vi cần có ranh giới rõ ràng: những gì đã xác minh, những gì đang điều tra và những gì chưa thể kiểm tra. Nếu evidence cho thấy một hệ thống phụ thuộc có khả năng bị ảnh hưởng, mở rộng scope theo quy trình và ghi lý do.

## 5. Thu thập đầu vào và bảo toàn evidence

Review cần sử dụng evidence từ incident response và các nguồn vận hành. Trước khi phân tích, xác định nguồn nào đã được thu thập, ai quản lý, thời điểm, tính toàn vẹn và giới hạn của từng nguồn.

Các nguồn thường hữu ích:

- Incident timeline, incident ticket và quyết định containment.
- Alert, SIEM event, EDR telemetry và cloud audit log.
- Network flow, DNS query, proxy, firewall và load balancer log.
- API gateway, application, authentication và authorization log.
- IAM policy, role assignment, service account và token issuance record.
- Container runtime, orchestration event, image digest và deployment history.
- Database audit, query log, object access log và storage policy.
- Secret manager, KMS, certificate issuance và key rotation record.
- CI/CD pipeline, source control, build provenance và artifact registry.
- Change management, service catalog, asset inventory và ownership record.
- Vendor notification, support case và third-party access record.

Bảo toàn evidence theo quy trình incident response. Ghi nhận nguồn, người thu thập, thời gian, phương pháp, hash hoặc cơ chế integrity khi phù hợp. Không chỉnh sửa bản gốc trong quá trình phân tích. Bản sao phục vụ điều tra cần được lưu ở vị trí có quyền truy cập và retention phù hợp.

### 5.1. Evidence register

| Trường | Mô tả |
|---|---|
| Evidence ID | Mã tham chiếu duy nhất. |
| Source | Hệ thống hoặc người cung cấp evidence. |
| Time range | Khoảng thời gian dữ liệu bao phủ. |
| Collected at | Thời điểm thu thập. |
| Collector | Người hoặc service identity thực hiện. |
| Method | Export, API query, image acquisition hoặc log collection. |
| Integrity | Hash, signature hoặc biện pháp bảo đảm toàn vẹn. |
| Scope | Asset, tenant, region hoặc hệ thống liên quan. |
| Limitations | Retention gap, clock skew, missing fields hoặc sampling. |
| Storage reference | Vị trí lưu trữ có kiểm soát. |

Không đưa secret, token hoặc dữ liệu cá nhân nguyên vẹn vào tài liệu review. Sử dụng reference, fingerprint an toàn hoặc bản đã redaction.

## 6. Dựng lại timeline sự cố

Timeline là nền tảng để nối các quan sát thành một chuỗi hành động có thể kiểm tra. Thời gian từ nhiều hệ thống có thể khác nhau do timezone, clock drift, ingest delay hoặc log buffering.

Các mốc cần tìm:

- Hoạt động trinh sát hoặc truy cập ban đầu.
- Request, exploit attempt hoặc authentication bất thường đầu tiên.
- Thời điểm credential bị lạm dụng hoặc token được phát hành.
- Thay đổi quyền, cấu hình, DNS, route hoặc firewall.
- Lateral movement giữa các service hoặc network segment.
- Truy cập, truy vấn hoặc export dữ liệu.
- Persistence, scheduled task, new account hoặc deployment bất thường.
- Alert đầu tiên và thời điểm analyst xác nhận.
- Containment, revoke credential, isolate host hoặc block route.
- Eradication, recovery và xác minh dịch vụ.
- Thay đổi khẩn cấp sau sự cố.

Mỗi sự kiện nên có timestamp gốc, timezone, nguồn log, asset, actor, action và độ tin cậy. Khi chuẩn hóa về UTC, vẫn giữ giá trị gốc để truy vết. Không khẳng định thứ tự chính xác nếu clock skew hoặc log retention không cho phép.

~~~mermaid
flowchart TD
    A[Initial access] --> B[Execution on exposed asset]
    B --> C[Credential or token abuse]
    C --> D[Privilege expansion]
    D --> E[Lateral movement]
    E --> F[Data access or impact]
    F --> G[Detection and containment]
    G --> H[Eradication and recovery]
    H --> I[Attack surface review]
    I --> J[Remediation and verification]
~~~

Sơ đồ là mô hình minh họa. Timeline thực tế có thể có nhánh song song, nhiều điểm vào hoặc một số bước chưa được xác nhận. Dùng trạng thái confirmed, probable và unknown để phân biệt mức độ chắc chắn.

## 7. Xác định tài sản bị tác động và tài sản liên quan

Không chỉ kiểm tra host được nêu trong alert. Một tài sản có thể là điểm vào, pivot, nơi lưu credential, nơi xử lý dữ liệu hoặc dependency được attacker lợi dụng.

Kiểm kê:

- Public IP, domain, subdomain, endpoint và certificate.
- VM, container, pod, serverless function và workload.
- API, gateway, ingress, reverse proxy và load balancer.
- Database, queue, cache, object storage và search index.
- Identity provider, directory, role, group và service account.
- CI/CD runner, build agent, source repository và artifact registry.
- SaaS, support portal, vendor connection và remote access.
- Backup, snapshot, image, template và disaster recovery asset.
- Thiết bị mạng, endpoint người dùng và hệ thống quản trị.
- Tài sản shadow IT hoặc tài sản không có owner được phát hiện trong evidence.

Với mỗi asset, ghi asset ID ổn định, owner, môi trường, criticality, exposure, dữ liệu xử lý, dependency, thời gian hoạt động và nguồn inventory. IP hoặc hostname đơn lẻ có thể thay đổi; cần giữ lịch sử ánh xạ để tránh gán sai owner.

## 8. Rà soát điểm vào ban đầu

Điểm vào là nơi attacker lần đầu có khả năng tương tác với hệ thống hoặc nơi bằng chứng cho thấy quyền truy cập trái phép bắt đầu.

Các nhóm điểm vào cần xem xét:

- Public web và API endpoint.
- VPN, remote desktop, SSH, bastion và remote management.
- Identity federation, SSO, OAuth application và password reset.
- Email, collaboration platform và file sharing.
- Public cloud service, storage, control plane và metadata endpoint.
- Vendor access, support account và managed service.
- CI/CD webhook, package registry và build pipeline.
- DNS, certificate, subdomain và domain takeover condition.
- Thiết bị mạng, firmware, management interface và exposed protocol.
- Endpoint người dùng, browser extension và software distribution.

Đối chiếu điểm vào với inventory và network exposure trước sự cố. Tìm endpoint không có owner, route legacy, API version cũ, public test environment, tài khoản nhà cung cấp hết hạn hoặc service có thể truy cập trực tiếp ngoài gateway.

Không mặc định điểm vào đầu tiên là nguyên nhân duy nhất. Attacker có thể đã có credential từ trước hoặc đi vào qua một hệ thống bên thứ ba. Ghi rõ evidence nào xác nhận initial access và giả thuyết nào chưa được chứng minh.

## 9. Dựng attack path từ evidence

Attack path mô tả chuỗi điều kiện và hành động cho phép attacker tiến từ một điểm tiếp cận tới tài sản hoặc tác động mục tiêu.

Một đường tấn công có thể gồm:

1. Điểm vào có thể tiếp cận.
2. Lỗ hổng, cấu hình yếu hoặc credential bị lộ.
3. Quyền ban đầu của actor.
4. Trust boundary bị vượt qua.
5. Quyền hoặc danh tính được sử dụng tiếp.
6. Kết nối tới service hoặc data store khác.
7. Truy cập dữ liệu, thay đổi cấu hình hoặc duy trì hiện diện.
8. Tác động cuối cùng.

~~~mermaid
flowchart LR
    E[Exposed API] --> V[Authorization weakness]
    V --> U[Low privilege user context]
    U --> S[Over-privileged service]
    S --> D[(Sensitive data store)]
    S --> Q[Queue or worker]
    Q --> X[Secondary system]
    D --> I[Data exposure]
    X --> I
~~~

Khi dựng path, phân biệt hành động đã quan sát với bước suy luận. Ví dụ log chứng minh service account đã truy vấn database; điều đó không tự chứng minh attacker đã đọc mọi bảng. Cần evidence bổ sung về query, result, export hoặc data access.

Một path có thể bị chặn ở nhiều điểm. Ghi nhận cả kiểm soát đã hoạt động để giữ lại những biện pháp hiệu quả.

## 10. Rà soát identity và credential

Identity thường là yếu tố nối nhiều tài sản. Một credential có quyền rộng hoặc được dùng chung có thể biến một điểm vào nhỏ thành đường di chuyển ngang.

Rà soát:

- User account, privileged account và service account đã xuất hiện trong timeline.
- Role, group, permission và policy trước/sau sự cố.
- Token issuer, audience, scope, expiry và delegation.
- API key, access key, SSH key, certificate và client secret.
- Workload identity và service-to-service authentication.
- MFA, conditional access và session lifetime.
- Tài khoản inactive, orphaned, shared hoặc vendor account.
- Quy trình cấp, rotate, revoke và break-glass.
- Quyền của support, operator và automation.
- Quan hệ trust giữa domain, tenant, cloud account và identity provider.

Kiểm tra credential có được tái sử dụng, cấp quá rộng, không hết hạn, lưu trong artifact hoặc có thể dùng ở audience khác không. Xác định token hoặc key nào đã bị revoke và những bản sao nào có thể còn hiệu lực.

Nếu một service account bị lạm dụng, tìm mọi workload và pipeline dùng cùng identity. Việc đổi secret ở một service không đủ nếu credential cũ còn được lưu trong worker, backup hoặc môi trường khác.

## 11. Rà soát privilege escalation và lateral movement

Sau điểm vào ban đầu, attacker có thể khai thác quyền quá rộng, trust relationship, cấu hình mạng hoặc quyền điều khiển workload để mở rộng phạm vi.

Các đường cần kiểm tra:

- Local privilege escalation và quyền quản trị hệ điều hành.
- Cloud IAM role assumption và permission escalation.
- Kubernetes service account, RBAC, secret và control plane access.
- Service-to-service token có scope rộng.
- Shared administrator credential hoặc SSH key.
- Trust giữa tenant, domain, subscription hoặc account.
- Network segment cho phép kết nối không cần thiết.
- CI/CD runner có quyền truy cập production.
- Backup hoặc management plane có quyền rộng.
- Worker, queue consumer và automation dùng quyền của service.

Tìm những đường tấn công tương tự ở asset cùng nhóm, cùng image, cùng template hoặc cùng policy. Đừng chỉ vá tài khoản cụ thể nếu nguyên nhân là một role được gán cho cả nhóm workload.

## 12. Rà soát data flow và ranh giới tin cậy

Một sự cố rò rỉ dữ liệu hoặc thay đổi trái phép cần được xem xét theo luồng dữ liệu hoàn chỉnh: nguồn, xử lý, lưu trữ, truyền tải và nơi tiêu thụ.

Xác định:

- Dữ liệu nào bị truy cập, thay đổi hoặc có nguy cơ bị lộ.
- Nguồn dữ liệu và hệ thống downstream.
- API, queue, event, file transfer hoặc replication path.
- Ranh giới giữa Internet, DMZ, application, data layer và vendor.
- Mã hóa khi truyền và khi lưu.
- Authorization ở từng service và data store.
- Cache, export, backup, analytics và search index.
- Data retention, deletion và khả năng phục hồi.
- Data classification và tenant separation.

~~~mermaid
flowchart LR
    A[External request] --> B[API gateway]
    B --> C[Application service]
    C --> D[(Primary database)]
    C --> E[Event broker]
    E --> F[Analytics worker]
    F --> G[(Analytics store)]
    C --> H[Object storage]
    D --> I[Backup]
    H --> I
    style B fill:#e8f1ff,stroke:#4776b8
    style C fill:#e8f1ff,stroke:#4776b8
~~~

Sơ đồ data flow cần thể hiện trust boundary và identity trên mỗi hop. Nếu attacker truy cập được dữ liệu qua export job hoặc analytics store, chỉ khóa endpoint ban đầu không đủ.

Không giả định dữ liệu đã được xóa chỉ vì bản ghi chính không còn. Kiểm tra replica, cache, backup, log, data lake và file export theo policy lưu trữ.

## 13. Rà soát cloud, network và configuration surface

Sự cố có thể bắt nguồn từ cấu hình cloud hoặc network làm lộ dịch vụ, cho phép truy cập ngoài dự kiến hoặc tạo đường vòng qua kiểm soát trung tâm.

Kiểm tra:

- Security group, firewall, network ACL và route table.
- Public IP, load balancer, ingress và private endpoint.
- Cloud account, project, subscription và region.
- IAM policy, resource policy, permission boundary và trust policy.
- Public bucket, snapshot, image và object ACL.
- Metadata service, control plane và management endpoint.
- DNS record, dangling CNAME và certificate SAN.
- Kubernetes ingress, network policy, RBAC và admission control.
- Configuration drift, IaC state và template dùng để tái tạo.
- Bastion, VPN, peering, transit gateway và private connectivity.
- Monitoring, metrics, debug và health endpoint.

Đối chiếu cấu hình trước sự cố, trong sự cố và sau containment. Một thay đổi khẩn cấp có thể tạm thời đóng exposure nhưng không giải quyết nguồn tạo ra cấu hình. Tìm pipeline, template hoặc policy có thể tái áp dụng cấu hình cũ.

## 14. Rà soát application, API và runtime

Đối với ứng dụng và API, review cần xem cả route công khai, route nội bộ, phiên bản cũ, chức năng quản trị và luồng bất đồng bộ.

Rà soát:

- API inventory và route discovery.
- Authentication, authorization và object-level access.
- Input validation, deserialization và injection sink.
- File upload, download, preview và export.
- Error handling, stack trace và debug mode.
- CORS, cache, cookie và security header.
- GraphQL resolver, WebSocket channel và gRPC method.
- Legacy API version, undocumented endpoint và test route.
- Feature flag, plugin, extension và dynamic code loading.
- Runtime dependency, package và image digest.
- Secret/configuration trong bundle, environment và log.
- Rate limit, abuse control và workflow state.

So sánh route và cấu hình hiện tại với thời điểm sự cố. Nếu route đã bị gỡ, kiểm tra các API version khác hoặc origin endpoint có thể cung cấp cùng chức năng.

## 15. Rà soát endpoint, email và thiết bị người dùng

Nếu sự cố bắt đầu từ endpoint hoặc tài khoản người dùng, xem xét cả thiết bị, phần mềm và đường phân phối cấu hình.

Kiểm tra:

- EDR coverage và trạng thái sensor.
- Patch level, OS build và phần mềm dễ bị tổn thương.
- Local admin, credential cache và browser session.
- Extension, script, macro và application allowlisting.
- Email gateway, attachment handling và link protection.
- Device management, compliance state và disk encryption.
- Remote support tool và quyền truy cập vendor.
- USB, removable media và thiết bị ngoại vi theo phạm vi sự cố.
- Local secret, SSH key, certificate và developer credential.
- Backup endpoint và cơ chế restore.

Tìm thiết bị khác có cùng image, policy, software version hoặc người dùng có cùng quyền. Nếu sự cố xuất phát từ một endpoint không được quản lý, cần đánh giá inventory gap và cách phát hiện thiết bị mới.

## 16. Rà soát vendor và software supply chain

Bên thứ ba có thể là điểm vào, nơi lưu dữ liệu, thành phần build hoặc một trust relationship. Review cần xác định rủi ro vượt khỏi ranh giới tổ chức.

Rà soát:

- Vendor identity và tài khoản hỗ trợ.
- VPN, remote access, API key và certificate của đối tác.
- Phạm vi dữ liệu vendor được phép truy cập.
- SaaS integration, OAuth consent và webhook.
- Source repository, CI/CD runner và build artifact.
- Package registry, dependency, container base image và plugin.
- SBOM, provenance, signing key và release process.
- Quyền truy cập khi hợp đồng hoặc hỗ trợ kết thúc.
- Thông báo sự cố từ vendor và thời điểm tổ chức nhận được.
- Điều khoản thông báo, retention và quyền điều tra.

Nếu một dependency bị xâm phạm, xác định artifact nào chứa dependency đó, build nào đã sử dụng và workload nào đang chạy. Nếu vendor account bị lạm dụng, kiểm tra các account, token và integration có cùng trust model.

Không kết luận vendor là nguyên nhân chỉ vì một request đến từ hạ tầng vendor. Cần evidence về identity, request, quyền và trách nhiệm của từng bên.

## 17. Kiểm tra persistence và đường quay lại

Containment có thể chặn điểm vào đã biết nhưng attacker có thể còn persistence hoặc một đường truy cập khác.

Các khu vực cần kiểm tra theo phạm vi sự cố:

- User và service account mới hoặc thay đổi bất thường.
- SSH key, authorized key, certificate và API token mới.
- Scheduled task, cron job, startup item và service.
- Container image, sidecar, init container và deployment manifest.
- Cloud access key, role trust, policy và automation.
- OAuth app, refresh token, webhook và integration.
- DNS record, proxy, firewall rule và remote access configuration.
- CI/CD pipeline, runner, build hook và artifact.
- Backup, snapshot hoặc template có thể khôi phục persistence.
- Mail forwarding, inbox rule và delegation.
- Monitoring agent hoặc security tool bị thay đổi.

Sử dụng evidence và phương pháp điều tra đã được phê duyệt. Không thực hiện hành động phá hủy hoặc xóa artifact trước khi nhóm incident response bảo toàn bằng chứng. Sau eradication, retest các đường quay lại để xác minh persistence không còn và không có cơ chế tự tái tạo.

## 18. Đánh giá kiểm soát đã hoạt động và khoảng trống kiểm soát

Không chỉ liệt kê những gì thất bại. Cần xác định kiểm soát nào đã giới hạn tác động, phát hiện hành vi hoặc giúp phục hồi.

Đánh giá theo từng giai đoạn:

| Giai đoạn | Kiểm soát cần xem xét |
|---|---|
| Prevention | Secure configuration, patching, MFA, least privilege, segmentation, input validation. |
| Detection | EDR, SIEM, cloud audit, anomaly detection, DNS/network monitoring. |
| Containment | Network isolation, token revocation, account disable, firewall block. |
| Eradication | Image rebuild, secret rotation, persistence removal, policy correction. |
| Recovery | Restore validation, integrity check, access review, monitoring tăng cường. |
| Learning | Asset inventory, threat model, detection rule, runbook và training. |

Với mỗi kiểm soát, ghi:

- Kiểm soát được thiết kế để ngăn hoặc phát hiện điều gì?
- Nó đã được triển khai trên tài sản nào?
- Nó có hoạt động tại thời điểm sự cố không?
- Attacker đã bypass, né tránh hay không chạm tới nó?
- Evidence nào chứng minh hiệu quả hoặc thất bại?
- Điều kiện nào khiến kiểm soát không bao phủ?
- Có thể tăng coverage hoặc cải thiện tín hiệu bằng cách nào?

Một kiểm soát không phát cảnh báo có thể do log không được thu thập, parser lỗi, retention thiếu, rule không bao phủ hoặc alert không được triage. Phân biệt các nguyên nhân này để chọn hành động đúng.

## 19. Phân tích root cause và contributing factors

Root cause analysis cần đi xa hơn việc ghi "server chưa vá" hoặc "người dùng bấm link". Cần tìm điều kiện kỹ thuật và tổ chức khiến sự cố có thể xảy ra và kéo dài.

Nhóm yếu tố thường gặp:

- Asset không được inventory hoặc không có owner.
- Exposure tồn tại lâu nhưng không được rà soát.
- Identity có quyền rộng hoặc credential dùng chung.
- Trust boundary không rõ hoặc không được enforce.
- Service nội bộ tin request từ mạng nội bộ.
- Dependency hoặc image không có quy trình cập nhật.
- Logging không đủ để nhận diện hành động.
- Alert không có owner hoặc SLA.
- Quy trình change không bao phủ DNS, cloud và vendor.
- Backup hoặc template giữ cấu hình cũ.
- Exception không có expiry hoặc review.
- Thiếu test cho đường truy cập phụ.

Dùng causal chain để nối điều kiện và kết quả. Tránh dừng ở một yếu tố đơn lẻ nếu evidence cho thấy nhiều điều kiện cùng cần thiết.

Ví dụ: một endpoint admin có thể truy cập từ Internet do security group rộng; endpoint không yêu cầu MFA; service account có quyền đọc nhiều tenant; logging không ghi actor; alert không được tạo vì route không nằm trong inventory. Mỗi yếu tố góp phần tạo ra một phần của attack path.

## 20. Tìm tài sản và đường tấn công tương tự

Một finding trên một asset có thể chỉ là biểu hiện của mẫu cấu hình hoặc quy trình chung.

Tìm các nhóm tương tự:

- Cùng image, package, base image hoặc deployment template.
- Cùng security group, IAM role, trust policy hoặc network segment.
- Cùng API gateway, framework, middleware hoặc route pattern.
- Cùng service account, secret hoặc certificate authority.
- Cùng vendor, SaaS integration hoặc CI/CD runner.
- Cùng DNS zone, domain registrar hoặc certificate profile.
- Cùng storage policy, backup configuration hoặc export workflow.
- Cùng môi trường, region, tenant hoặc business unit.
- Cùng owner team hoặc quy trình change.

Dùng stable attribute để xác định phạm vi, không chỉ tìm bằng hostname hoặc tên service. Kết quả tìm kiếm cần được xác minh vì hai tài sản có tên giống nhau có thể khác cấu hình và ownership.

Nếu phát hiện cùng root cause ở asset khác, tạo finding riêng hoặc liên kết theo parent issue tùy hệ thống quản lý. Mỗi asset vẫn cần owner, scope, deadline và evidence retest.

## 21. Đánh giá tác động và mức độ ưu tiên

Ưu tiên remediation theo khả năng attacker tái sử dụng đường tấn công, mức độ phơi lộ và tác động tới tổ chức.

Các yếu tố:

- Internet exposure và khả năng truy cập từ nguồn không tin cậy.
- Criticality của tài sản và dữ liệu.
- Quyền của identity hoặc workload liên quan.
- Khả năng di chuyển ngang và blast radius.
- Đường truy cập tới control plane hoặc security tooling.
- Mức độ phổ biến của root cause trên nhiều asset.
- Credential hoặc key có thể dùng ở nhiều hệ thống.
- Evidence về exploitation hoặc data access.
- Khả năng tái tạo cấu hình dễ bị tổn thương.
- Thời gian tồn tại và mức độ phát hiện hiện tại.
- Phụ thuộc vendor hoặc thời gian cần phối hợp bên ngoài.

Có thể dùng ma trận:

| Exposure | Impact | Hướng ưu tiên |
|---|---|---|
| Public, dễ truy cập | Critical/high | Xử lý khẩn cấp, xác minh containment và tìm asset tương tự. |
| Internal, có quyền rộng | High | Giới hạn identity, phân đoạn và kiểm tra đường lateral movement. |
| Limited access, dữ liệu nhạy cảm | High | Kiểm tra authorization, data flow và audit. |
| Low exposure, impact thấp | Medium/low | Đưa vào backlog có owner, deadline và theo dõi. |
| Chưa rõ exposure hoặc impact | Unknown | Thu thập evidence nhanh để giảm bất định trước khi hạ ưu tiên. |

Không hạ mức độ chỉ vì điểm vào ban đầu đã bị chặn. Các credential, route phụ hoặc bản sao có thể còn tồn tại.

## 22. Xây dựng remediation plan sau sự cố

Mỗi action cần xử lý một điều kiện cụ thể và có cách xác minh kết quả.

Một remediation record nên có:

- Finding hoặc review item ID.
- Mô tả vấn đề và evidence.
- Asset, owner và phạm vi.
- Root cause hoặc contributing factor.
- Action cụ thể.
- Priority và lý do.
- Owner thực hiện và reviewer.
- Due date và dependency.
- Risk reduction mong đợi.
- Tiêu chí pass/fail.
- Evidence cần lưu.
- Kế hoạch rollback hoặc xử lý gián đoạn.
- Trạng thái và lịch retest.

Nhóm action có thể gồm:

- Loại bỏ endpoint hoặc tài sản không còn cần thiết.
- Vá package, rebuild image và triển khai đầy đủ.
- Giảm quyền IAM, service account và token scope.
- Rotate/revoke credential và certificate.
- Siết firewall, security group và network route.
- Bổ sung authorization tại service sở hữu tài nguyên.
- Chặn đường truy cập trực tiếp bỏ qua gateway.
- Sửa data flow, encryption, storage policy và retention.
- Cải thiện logging, alert, inventory và ownership.
- Sửa IaC/template để cấu hình cũ không tái xuất.
- Cập nhật vendor access và software supply chain controls.

Tránh action chung chung như "tăng cường bảo mật" hoặc "cải thiện monitoring". Viết rõ thay đổi, tài sản, owner và cách kiểm tra.

## 23. Cập nhật inventory, data flow và threat model

Sau review, tài liệu kiến trúc cần phản ánh trạng thái đã được xác minh.

Cập nhật:

- Asset inventory và ownership.
- External exposure và service endpoint.
- Identity inventory, role và trust relationship.
- Data flow, storage, replication và export.
- Trust boundary và network segmentation.
- API catalog và version lifecycle.
- Cloud account, resource và dependency.
- Vendor integration và access path.
- Software component, SBOM và build provenance.
- Threat model, attack tree và abuse case.
- Detection coverage và telemetry source.
- Exception, accepted risk và review date.

Mỗi thay đổi nên có ngày, nguồn evidence và owner. Giữ lịch sử để có thể biết sơ đồ trước sự cố khác gì trạng thái sau remediation. Không sửa sơ đồ thành trạng thái lý tưởng nếu chưa triển khai hoặc chưa xác minh.

## 24. Cải thiện detection và monitoring

Một review có giá trị cần chuyển những gì học được thành khả năng phát hiện sớm hơn.

Các cải tiến có thể gồm:

- Alert khi public exposure thay đổi ngoài change window.
- Phát hiện DNS record, certificate SAN hoặc subdomain mới.
- Theo dõi role, group, policy và service account change.
- Alert khi workload gọi endpoint hoặc resource ngoài baseline.
- Ghi nhận API action, actor, tenant và resource ID.
- Theo dõi secret issuance, rotation và revoke.
- Kiểm tra image digest, package và deployment drift.
- Phát hiện public storage, snapshot và artifact mới.
- Bổ sung telemetry cho queue, worker và service-to-service.
- Cải thiện correlation giữa identity, network và data access.
- Xác định owner, severity và response runbook cho từng alert.

Mỗi detection mới cần có nguồn dữ liệu, logic, test case, owner, expected response và giới hạn. Một rule không được kiểm thử có thể tạo false positive hoặc false negative mới.

## 25. Xác minh remediation và kiểm tra không tái diễn

Khi action được báo hoàn thành, cần xác minh trên tài sản thực tế. Evidence triển khai không tự chứng minh risk reduction.

Retest có thể bao gồm:

1. Kiểm tra asset và instance thuộc scope.
2. Xác minh cấu hình, package, identity hoặc endpoint đã thay đổi.
3. Kiểm tra đường tấn công gốc không còn hoạt động.
4. Kiểm tra các đường tương tự và route thay thế.
5. Kiểm tra credential cũ đã revoke.
6. Kiểm tra template, image và pipeline không tái tạo cấu hình cũ.
7. Kiểm tra log và detection rule mới phát tín hiệu đúng.
8. Chạy negative test và regression test phù hợp.
9. Ghi evidence, giới hạn và người review.
10. Cập nhật finding và residual risk.

Nếu một hành động mới chỉ giảm exposure nhưng không loại bỏ nguyên nhân, ghi rõ residual risk và thời hạn. Không đánh dấu action fixed nếu chưa đủ evidence.

## 26. Quản lý rủi ro còn lại và ngoại lệ

Một số hệ thống legacy hoặc phụ thuộc vendor không thể thay đổi ngay. Risk acceptance cần được quản lý có thời hạn và điều kiện.

Record ngoại lệ nên gồm:

- Rủi ro và đường tấn công còn tồn tại.
- Asset và dữ liệu bị ảnh hưởng.
- Lý do chưa thể remediation.
- Compensating control đang áp dụng.
- Bằng chứng kiểm tra hiệu lực của control.
- Risk owner và người phê duyệt.
- Ngày bắt đầu, expiry và review schedule.
- Điều kiện làm ngoại lệ mất hiệu lực.
- Kế hoạch chuyển đổi hoặc loại bỏ nguyên nhân.
- Trigger để mở lại khi threat hoặc exposure thay đổi.

Không dùng risk acceptance để thay thế remediation lâu dài mà không có quyết định và thời hạn. Khi có evidence mới về exploitation hoặc thay đổi exposure, đánh giá lại ngay.

## 27. Điều phối review và tránh blame

Review hiệu quả cần sự tham gia của incident response, security engineering, platform, application owner, cloud/network, identity, data owner và vendor management khi liên quan.

Cách điều phối:

- Chỉ định facilitator và owner cho từng workstream.
- Dùng timeline và evidence chung có kiểm soát truy cập.
- Phân biệt facts, hypotheses và unknowns.
- Ghi bất đồng và bằng chứng cần bổ sung.
- Tránh đưa dữ liệu nhạy cảm không cần thiết vào biên bản.
- Xác định action owner có quyền thực hiện thay đổi.
- Escalate khi action phụ thuộc nhiều nhóm hoặc vendor.
- Theo dõi blocker và quyết định có thời hạn.
- Ghi nhận kiểm soát đã hoạt động tốt để duy trì.
- Tập trung vào cải thiện hệ thống, quyền hạn, công cụ và quy trình.

Không dùng review để gán lỗi cá nhân dựa trên một alert bị bỏ qua hoặc một change thiếu thông tin nếu chưa hiểu bối cảnh, trách nhiệm và thiết kế kiểm soát. Mục tiêu là xây dựng điều kiện để lỗi tương tự khó xảy ra và dễ được phát hiện hơn.

## 28. Chỉ số theo dõi sau incident review

Đo lường nên tập trung vào thay đổi thực tế của bề mặt tấn công và khả năng kiểm soát, không chỉ số lượng action đóng.

| Chỉ số | Ý nghĩa |
|---|---|
| Review coverage | Tỷ lệ asset và trust boundary trong scope đã được rà soát. |
| Unknown asset count | Số tài sản mới hoặc chưa có owner được phát hiện. |
| Exposure reduction | Số endpoint, port hoặc quyền công khai được loại bỏ/giới hạn. |
| Privilege reduction | Mức giảm quyền rộng hoặc credential dùng chung. |
| Attack path closure | Tỷ lệ đường tấn công đã có evidence xác minh bị chặn. |
| Remediation aging | Thời gian action mở theo mức ưu tiên. |
| Retest pass rate | Tỷ lệ remediation đạt tiêu chí retest. |
| Recurrence rate | Tỷ lệ root cause hoặc cấu hình dễ bị tổn thương tái xuất. |
| Detection coverage | Tỷ lệ tài sản/luồng quan trọng có telemetry và alert phù hợp. |
| Evidence completeness | Tỷ lệ finding có evidence, owner và decision đầy đủ. |
| Exception aging | Thời gian ngoại lệ còn hiệu lực và quá hạn review. |
| Time to detect | Thời gian từ hành vi liên quan đến detection hợp lệ. |

Báo cáo theo asset class, owner, root cause và loại kiểm soát. Không coi một action được đánh dấu done là bằng chứng risk reduction nếu chưa có retest.

## 29. Tình huống thực hành: API bị lạm dụng để truy cập dữ liệu tenant khác

Một nền tảng SaaS phát hiện user của tenant A đọc được tài liệu thuộc tenant B bằng cách thay document ID. Incident response xác nhận request đã đi qua API Gateway, Document Service truy vấn storage bằng service identity có quyền đọc toàn bộ bucket. Audit log ở storage không giữ actor ban đầu. Export Worker cũng dùng cùng quyền service.

### 29.1. Dựng lại đường tấn công

- Điểm vào là API endpoint có thể truy cập từ Internet.
- Authentication xác minh user nhưng Document Service không kiểm tra ownership của từng document.
- Service identity có quyền đọc toàn bộ bucket.
- Export Worker nhận document ID từ queue và dùng cùng quyền rộng.
- Storage log chỉ ghi service identity, không liên kết đầy đủ với initiating user.
- Một số API version cũ vẫn dùng cùng data access library.

### 29.2. Rà soát bề mặt liên quan

Tìm tất cả endpoint đọc document, attachment, preview, history và export. Kiểm tra mọi tenant, API version, worker, region, cache và storage bucket. Xác định service account nào có quyền tương tự, token nào có thể truy cập bucket và liệu có đường gọi trực tiếp storage.

### 29.3. Remediation và xác minh

- Bổ sung object-level authorization trong Document Service.
- Giới hạn storage access theo service và prefix/tenant khi kiến trúc cho phép.
- Tách identity cho Document Service và Export Worker.
- Gắn actor, tenant và correlation context vào job; xác minh lại tại consumer.
- Bảo vệ API version cũ và gỡ route không còn hỗ trợ.
- Kiểm tra cache, signed URL và file export đã phát hành.
- Cập nhật audit để liên kết actor ban đầu với workload.
- Retest positive và cross-tenant negative case trên mọi route và worker.
- Quét các service khác dùng cùng identity hoặc library.

Closure chỉ được xem xét khi đường truy cập chéo tenant đã bị chặn trên toàn bộ scope và evidence chứng minh các workload đang chạy policy mới.

## 30. Tình huống thực hành: credential vendor bị lạm dụng

Một tài khoản hỗ trợ của nhà cung cấp bị sử dụng ngoài lịch bảo trì. Tài khoản có quyền remote access tới một network segment chứa hệ thống quản trị. Incident response đã disable account và chặn phiên kết nối.

Review cần xác định:

- Account được cấp cho cá nhân hay dùng chung.
- MFA, session expiry và approval có được enforce không.
- Vendor có thể truy cập những host và port nào.
- Credential hoặc certificate có được dùng ở hệ thống khác không.
- Có session, API token hoặc key khác còn hiệu lực không.
- Log có ghi actor, device, source IP và hành động không.
- Tài khoản có thể được cấp lại tự động qua identity sync không.
- Các vendor khác có cùng cấu hình và quyền tương tự không.

Action có thể gồm chuyển sang named identity, JIT access, MFA, approval theo ticket, giới hạn host/port, session recording phù hợp, expiry tự động và review vendor access định kỳ. Retest cần xác minh account cũ không còn truy cập, đường cấp lại đã được kiểm soát và các vendor account tương tự đã được rà soát.

## 31. Checklist thực hiện Post-incident attack surface review

### Chuẩn bị

- [ ] Containment và yêu cầu bảo toàn evidence đã được phối hợp.
- [ ] Incident scope, time window và owner được xác định.
- [ ] Evidence register có nguồn, thời gian, integrity và giới hạn.
- [ ] Facts, hypotheses và unknowns được phân biệt.
- [ ] Nhóm tham gia và người điều phối được chỉ định.

### Phân tích bề mặt tấn công

- [ ] Timeline được dựng từ nhiều nguồn và chuẩn hóa thời gian.
- [ ] Asset bị tác động và asset liên quan được kiểm kê.
- [ ] Điểm vào, route, port và endpoint được xác định.
- [ ] Identity, credential, role và trust relationship được rà soát.
- [ ] Privilege escalation và lateral movement được phân tích.
- [ ] Data flow, storage, replication và trust boundary được kiểm tra.
- [ ] Cloud, network, application, endpoint và vendor surface được rà soát.
- [ ] Persistence và đường quay lại được kiểm tra.
- [ ] Asset tương tự và cấu hình tái sử dụng được tìm kiếm.

### Cải thiện và xác minh

- [ ] Root cause và contributing factors có evidence.
- [ ] Kiểm soát hiệu quả và control gap được ghi nhận.
- [ ] Remediation có owner, priority, deadline và pass/fail criteria.
- [ ] Inventory, data flow, threat model và detection được cập nhật.
- [ ] Credential, policy, template và image liên quan được xử lý.
- [ ] Retest bao phủ đường tấn công gốc và đường tương tự.
- [ ] Residual risk và exception có owner, expiry và review.
- [ ] Evidence closure được lưu và có thể kiểm toán.
- [ ] Recurrence monitoring và action tracking được thiết lập.

## 32. Tiêu chí hoàn thành

Một post-incident attack surface review đạt chất lượng khi có thể chứng minh:

- Phạm vi review và giới hạn evidence được ghi rõ.
- Timeline có nguồn và độ tin cậy cho từng sự kiện quan trọng.
- Tài sản, điểm vào, identity, data flow và trust boundary liên quan đã được kiểm kê.
- Attack path được dựng từ evidence và phân biệt facts với giả thuyết.
- Root cause và contributing factors giải thích được vì sao sự cố xảy ra hoặc kéo dài.
- Các tài sản và đường tấn công tương tự đã được đánh giá.
- Kiểm soát hiệu quả, control gap và detection gap được ghi nhận.
- Remediation có owner, priority, deadline và tiêu chí xác minh.
- Inventory, kiến trúc, threat model và monitoring được cập nhật theo trạng thái thực tế.
- Credential và đường persistence liên quan đã được xử lý và xác minh.
- Retest chứng minh các đường tấn công trong scope đã được đóng hoặc giảm rủi ro theo quyết định có thẩm quyền.
- Residual risk và exception có thời hạn, owner và lịch review.
- Có action tracking và recurrence monitoring sau khi review kết thúc.

Nếu evidence chưa đủ để xác định một đường tấn công hoặc kết luận root cause, ghi rõ unknown và hành động thu thập bổ sung. Không biến giả thuyết thành kết luận chỉ để hoàn tất báo cáo.

## Thuật ngữ cần nhớ

- **Post-incident review:** hoạt động rà soát sau sự cố để xác định nguyên nhân và cải thiện hệ thống.
- **Attack surface:** tập hợp tài sản, điểm vào và đường tương tác có thể bị lợi dụng.
- **Attack path:** chuỗi điều kiện và hành động dẫn từ điểm tiếp cận tới tài sản hoặc tác động mục tiêu.
- **Initial access:** điểm hoặc phương thức attacker dùng để có quyền truy cập ban đầu.
- **Lateral movement:** di chuyển từ một hệ thống hoặc danh tính sang hệ thống khác.
- **Privilege escalation:** tăng quyền vượt mức được cấp ban đầu.
- **Persistence:** cơ chế giúp attacker duy trì hoặc khôi phục quyền truy cập.
- **Trust boundary:** ranh giới nơi danh tính, dữ liệu hoặc quyền cần được xác minh.
- **Data flow:** đường dữ liệu đi qua các thành phần và ranh giới của hệ thống.
- **Contributing factor:** điều kiện góp phần làm sự cố xảy ra hoặc tăng tác động.
- **Root cause:** nguyên nhân gốc cần xử lý để giảm khả năng tái diễn.
- **Evidence register:** danh mục evidence có nguồn, thời gian, integrity và giới hạn.
- **Containment:** hành động giới hạn phạm vi hoặc tác động của sự cố.
- **Eradication:** loại bỏ nguyên nhân, persistence hoặc thành phần độc hại.
- **Residual risk:** rủi ro còn lại sau các biện pháp xử lý.
- **Recurrence:** sự cố hoặc điều kiện dễ bị tổn thương tái xuất.

