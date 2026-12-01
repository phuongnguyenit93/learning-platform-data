# Xử lý sự cố lộ bí mật và phục hồi khả năng truy cập có kiểm soát

## 1. Khi bí mật bị lộ, cần xử lý cả credential và đường truy cập

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **Internal Developer Platform (IDP)** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn (*golden paths*). Service catalog ghi nhận owner và dependency; software template chuẩn hóa service; self-service API cấp secret binding, certificate, workload identity và tài nguyên nền tảng. Các capability này làm cho việc cấp quyền nhanh hơn, nhưng khi một credential bị lộ, tổ chức phải biết nó thuộc service nào, ai có thể sử dụng, consumer nào phụ thuộc và cách thay thế an toàn.

**Secret exposure incident** xảy ra khi password, API token, private key, certificate bundle, session credential, connection string hoặc dữ liệu xác thực khác bị truy cập, phát tán hay sử dụng ngoài phạm vi được phép. Giá trị có thể bị lộ trong Git, CI/CD logs, container image, workflow history, ticket, chat, máy developer, backup hoặc hệ thống quan sát. Một credential có thể đã bị sao chép mà không có dấu hiệu truy cập bất thường rõ ràng.

Phản ứng sự cố cần đạt bốn mục tiêu:

1. **Containment:** ngăn credential tiếp tục được sử dụng hoặc phát tán.
2. **Scope and evidence:** xác định dữ liệu, principal, service, consumer và hoạt động bị ảnh hưởng; bảo toàn bằng chứng cần thiết.
3. **Recovery:** cấp credential/identity mới trong boundary tin cậy và khôi phục dịch vụ theo thứ tự có kiểm soát.
4. **Prevention:** xử lý các bản sao, sửa đường rò rỉ, bổ sung kiểm soát và kiểm thử để ngăn tái diễn.

Chỉ xóa dòng secret khỏi một file không kết thúc sự cố. Chỉ rotate credential cũng chưa đủ nếu bản plaintext còn trong log, image, backup hoặc ticket. Ngược lại, purge mọi bản ghi ngay lập tức có thể phá hủy bằng chứng hoặc vi phạm retention. Incident response phải phối hợp **credential containment, data containment, service recovery và evidence preservation**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện và phân loại sự cố lộ password, token, private key, certificate và identity.
2. Đánh giá mức độ nghiêm trọng, blast radius và khả năng credential đã bị sử dụng.
3. Kích hoạt incident process, phân công incident commander và owner kỹ thuật.
4. Chọn cách disable, revoke, rotate hoặc replace theo semantics của provider.
5. Bảo toàn bằng chứng mà không phát tán lại secret.
6. Khôi phục workload, session, connection và quyền truy cập theo nguyên tắc least privilege.
7. Kiểm tra old credential bị từ chối và service hoạt động bằng identity mới.
8. Xử lý log, Git history, artifact, backup, external integrations và thông báo.
9. Thiết kế runbook, tabletop exercise, metrics và post-incident review.

## 2. Phân biệt exposure, compromise và misuse

Không phải mọi finding đều có cùng mức độ, nhưng một giá trị xuất hiện ngoài nơi dự kiến phải được xử lý có hệ thống.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Exposure** | Credential xuất hiện ở vị trí hoặc audience không được phép | Token trong CI log mà developer ngoài team có thể đọc |
| **Disclosure** | Credential được chia sẻ tới một người/hệ thống không được phép | Private key đính kèm ticket gửi vendor |
| **Compromise** | Có căn cứ hoặc nghi ngờ credential/identity đã bị bên không tin cậy kiểm soát | Access key xuất hiện trong repository public |
| **Misuse** | Credential được sử dụng cho hành động ngoài mục đích | API token gọi endpoint lạ |
| **Exfiltration** | Dữ liệu/credential bị lấy ra khỏi trust boundary | Secret store dump được tải về |
| **Persistence** | Kẻ tấn công duy trì quyền truy cập sau khi credential ban đầu bị xử lý | Tạo thêm user, token hoặc key mới |
| **Residual copy** | Bản sao còn tồn tại sau khi đã sửa nguồn chính | Token vẫn trong Git history hoặc backup |

Exposure không tự động chứng minh misuse, nhưng cũng không thể suy ra an toàn chỉ vì chưa thấy request lạ. Credential có thể đã bị copy và chờ sử dụng. Quyết định revoke cần dựa trên loại credential, quyền, audience, khả năng truy cập và độ tin cậy của bằng chứng.

### 2.1. Phân biệt finding với incident

Một scanner finding có thể là false positive hoặc test fixture. Người xử lý cần xác minh loại dữ liệu và vị trí mà không copy giá trị nghi ngờ vào chat, issue hoặc log khác. Nếu chưa thể chứng minh nó là dữ liệu giả, giữ trạng thái cần điều tra và đánh giá như credential có thể hoạt động.

### 2.2. Secret không phải loại dữ liệu nhạy cảm duy nhất

Sự cố có thể liên quan:

- Password, API key, bearer token và refresh token.
- Private key, signing key, certificate keystore và passphrase.
- Database connection string và signed URL.
- Session cookie, OAuth authorization code và recovery token.
- Cloud identity federation token và workload metadata.
- Personal data, customer payload hoặc dữ liệu nghiệp vụ.
- Internal topology, policy configuration và privileged resource identifiers.

Mức độ rủi ro phụ thuộc khả năng sử dụng, phạm vi quyền, thời hạn, môi trường và mức độ phát tán. Một log chứa customer data có thể cần quy trình privacy incident dù không có credential.

### 2.3. Giá trị đã hết hạn vẫn có thể là bằng chứng quan trọng

Credential đã hết hạn có thể không còn dùng được, nhưng vẫn giúp xác định:

- Secret có cùng giá trị được tái sử dụng ở nơi khác không.
- Refresh token hoặc session liên quan còn hiệu lực không.
- Key có được dùng để ký dữ liệu còn được tin không.
- Credential mới có được tạo từ cùng identity/permission không.
- Bản sao cũ cho thấy quy trình phát tán và audience.

Không bỏ qua finding chỉ vì metadata ghi expired. Xác minh semantics của issuer và các credential liên quan.

## 3. Các giai đoạn xử lý sự cố

Một incident response có thể được tổ chức thành các giai đoạn sau. Trong sự cố nghiêm trọng, một số hoạt động diễn ra song song; người điều phối phải giữ một timeline và decision log thống nhất.

~~~mermaid
flowchart TD
    A[Detect or report exposure] --> B[Triage and declare incident]
    B --> C[Scope identities, data and consumers]
    C --> D[Contain credential and access paths]
    D --> E[Preserve evidence and investigate activity]
    E --> F[Replace credential and recover service]
    F --> G[Verify old access denied and new access works]
    G --> H[Clean residual copies under retention policy]
    H --> I[Post-incident review and control improvements]
~~~

### 3.1. Detection

Nguồn phát hiện có thể là secret scanner, provider alert, SIEM, access anomaly, developer report, vendor notification, audit finding hoặc incident khác. Mỗi finding cần timestamp, source, resource scope và owner.

### 3.2. Triage

Xác định loại credential, quyền, môi trường, audience, thời hạn, khả năng truy cập và dấu hiệu sử dụng. Quyết định có cần khai báo incident và escalation ngay hay không.

### 3.3. Containment

Ngăn truy cập tiếp tục: revoke/disable credential, khóa principal, thu hồi session, giới hạn network, tạm dừng pipeline hoặc chặn đường phát tán. Chọn hành động theo threat và service impact.

### 3.4. Investigation and evidence

Bảo toàn audit logs, provider event, Git/CI metadata, image digest, access timeline và decision records. Tránh lưu thêm plaintext secret.

### 3.5. Recovery

Cấp credential/key mới, cập nhật consumer, khôi phục quyền tối thiểu và kiểm service health. Không bật lại credential bị nghi compromise chỉ để khôi phục nhanh.

### 3.6. Eradication and lessons

Xử lý bản sao theo policy, xóa persistence, sửa root cause, bổ sung test và theo dõi nguy cơ tái phát.

## 4. Vai trò và trách nhiệm trong incident

Incident cần một người điều phối và các owner rõ ràng. Không để nhiều nhóm cùng thực hiện revoke/rotate không phối hợp.

| Vai trò | Trách nhiệm |
| --- | --- |
| **Incident commander (IC)** | Xác định severity, ưu tiên, phân công, điều phối quyết định và cập nhật timeline |
| **Security incident lead** | Đánh giá compromise, threat activity, evidence và containment |
| **Service owner** | Xác định impact, consumer, recovery order và service validation |
| **Platform/IDP operator** | Điều phối secret manager, identity, workflow, runtime và catalog |
| **Credential/provider owner** | Thực hiện revoke/rotate tại nơi xác thực quyền |
| **SRE/on-call** | Theo dõi availability, traffic, rollout và phục hồi |
| **Data/privacy owner** | Đánh giá personal/customer data và nghĩa vụ thông báo |
| **Legal/compliance** | Hướng dẫn preservation, retention và external reporting theo policy |
| **Communications lead** | Chuẩn hóa thông tin cho nội bộ, khách hàng hoặc đối tác |

Một người có thể kiêm nhiều vai trò trong incident nhỏ, nhưng quyền phê duyệt và hành động đặc quyền cần được ghi nhận. Developer phát hiện sự cố nên biết cách báo cáo nhanh, không phải tự mình điều tra toàn bộ blast radius.

### 4.1. Incident commander duy trì một decision log

Ghi:

- Thời điểm phát hiện và khai báo.
- Finding/incident ID và severity.
- Credential reference, service/environment và owner.
- Quyết định disable/revoke/rotate và lý do.
- Người thực hiện và provider operation reference.
- Tác động dịch vụ, exception và risk acceptance.
- Bằng chứng xác minh và thời điểm đóng.

Không ghi plaintext secret, private key, raw token hoặc full connection string.

### 4.2. Break-glass có giới hạn

Trong incident, có thể cần quyền khẩn cấp để revoke token, disable principal hoặc thay key. Break-glass cần principal, scope, lý do/incident ID, thời hạn, audit và hậu kiểm. Không biến break-glass thành cách bỏ qua approval cho công việc thường ngày.

## 5. Triage: xác định mức độ nghiêm trọng và phạm vi

Triage nhanh nhưng có cấu trúc giúp tránh hai sai lầm: chờ quá lâu để containment hoặc revoke diện rộng gây outage không cần thiết.

### 5.1. Những câu hỏi đầu tiên

1. Dữ liệu nào bị lộ: password, token, private key, certificate bundle hay personal data?
2. Credential còn hiệu lực hoặc có thể refresh/derive credential khác không?
3. Credential thuộc production, staging, development hay tenant nào?
4. Quyền của principal là gì: read, write, admin, sign, decrypt hay deploy?
5. Ai có thể truy cập vị trí lộ: public, toàn tổ chức, một team hay vendor?
6. Bản ghi có thể đã được tải, clone, export, forward hoặc cache không?
7. Có dấu hiệu authentication hoặc action bất thường không?
8. Có shared consumers hoặc service khác dùng cùng credential không?
9. Provider hỗ trợ disable/revoke tức thì hay có delay/session cache?
10. Có nghĩa vụ privacy, legal hold hoặc external notification không?

### 5.2. Ma trận severity tham khảo

| Mức | Dấu hiệu | Hướng phản ứng |
| --- | --- | --- |
| **Critical** | Privileged production key/private signing key bị public hoặc có misuse; CA/root/tenant admin compromise | Khai báo incident ngay, containment khẩn, security/leadership escalation |
| **High** | Production credential có quyền ghi/admin hoặc audience rộng bị lộ ngoài team | Revoke/rotate khẩn theo provider semantics, kiểm activity và consumers |
| **Medium** | Credential scope hẹp hoặc staging bị lộ tới audience không được phép, chưa thấy misuse | Xác minh nhanh, rotate theo deadline ngắn, kiểm môi trường liên quan |
| **Low / confirmed test data** | Marker/test fixture không có khả năng xác thực, không chứa dữ liệu thật | Ghi nhận, xác minh nguồn và đóng finding theo quy trình |

Severity thực tế phải dựa trên impact, exploitability, exposure duration, privileges, environment và confidence. Một token read-only có thể vẫn nghiêm trọng nếu đọc được dữ liệu nhạy cảm.

### 5.3. Tách scope của credential khỏi scope của dữ liệu

Một credential có thể truy cập nhiều resource; một resource có thể được nhiều credential truy cập. Điều tra cần hai chiều:

- Credential → principal → permissions → resources/data.
- Resource/data → principals → credentials → consumers.

Không chỉ tìm mọi nơi xuất hiện chuỗi secret; cần xác định quyền và dữ liệu mà nó mở ra.

### 5.4. Xác định exposure window

Ghi các mốc:

- Credential được tạo/cấp.
- Lần đầu xuất hiện tại nơi không được phép.
- Thời điểm public/share/clone/export nếu biết.
- Thời điểm bị phát hiện.
- Thời điểm disable/revoke.
- Thời điểm old access bị từ chối.
- Thời điểm consumer hoàn tất recovery.

Nếu không biết chính xác thời điểm, ghi khoảng ước lượng và nguồn bằng chứng; không trình bày suy đoán như sự thật.

## 6. Nhận diện nguồn lộ và các bản sao

Credential có thể rời trust boundary qua nhiều đường. Tìm nguồn lộ giúp ngăn phát tán tiếp, xác định audience và biết cần xử lý bản sao ở đâu.

### 6.1. Git repository và source control

Kiểm:

- Commit, branch, tag, pull request và code review.
- Fork, mirror, clone và local checkout.
- CI checkout cache và build workspace.
- Package/source archive và release bundle.
- Git hosting audit, access log và webhook.

Xóa dòng secret khỏi HEAD không xóa nó khỏi commit history, fork, clone hoặc archive. Cần revoke credential trước; sau đó làm sạch repository theo quy trình source control và retention. Không coi force-push là cách thu hồi credential.

### 6.2. CI/CD và build system

Các vị trí cần kiểm:

- Console logs và step outputs.
- Environment dump, shell xtrace và command arguments.
- Artifacts, test reports và debug bundles.
- Runner workspace, cache và temporary files.
- Reusable workflows, pipeline templates và deployment summaries.
- Organization/project/environment variables.
- Runner registration token, deploy token và OIDC federation.

Một job có thể ghi secret ra log trước khi masking áp dụng hoặc tạo artifact không được scanner kiểm. Hãy xác định job, runner, audience và các bản sao.

### 6.3. Container images và package artifacts

Kiểm:

- Image layers và build context.
- Docker build args và environment.
- Package files, source maps và debug symbols.
- Registry mirrors, pull-through cache và deployment cache.
- Release archives, SBOM attachments và support bundles.

Xóa tag không nhất thiết xóa image blob hoặc mirror. Nếu secret nằm trong image layer, mọi bản image có layer đó cần được đánh giá; credential phải được revoke dù image bị xóa.

### 6.4. Logs, traces, metrics và workflow history

Kiểm:

- Application logs, access logs và exception output.
- OpenTelemetry span attributes, events và baggage.
- Metrics labels và exemplars.
- Workflow step output, retry queue, dead-letter queue và task history.
- APM/SIEM export, dashboard, saved query và alert.
- Email/chat/ticket integration.

Xác định downstream sinks và vendor recipients. Redaction ở UI không chứng minh backend history đã sạch.

### 6.5. Chat, email, ticket và support channels

Credential có thể bị paste vào:

- Chat message, thread, channel export.
- Email body, attachment và forwarding.
- Ticket description/comment/attachment.
- Screen recording, screenshot và meeting notes.
- Vendor support portal và file upload.

Hạn chế audience và xử lý bản sao theo chính sách của từng nền tảng. Không quote lại giá trị nghi ngờ trong incident report.

### 6.6. Developer workstation và thiết bị

Kiểm:

- Shell history, terminal scrollback và clipboard.
- Local config, dotfiles, IDE settings và debug output.
- Browser storage, download folder và password manager.
- Local container images, volumes và build cache.
- Laptop backup, sync folder và removable media.

Không yêu cầu developer gửi file chứa secret qua chat để điều tra. Dùng hướng dẫn secure collection hoặc công cụ endpoint management được phê duyệt.

### 6.7. Backup, snapshot và archive

Xác định:

- Backup của Git, CI, log store và secret manager.
- Database snapshots/exports.
- Volume/image snapshots.
- Object storage versioning.
- Archive, disaster recovery copies và vendor retention.

Backup có thể bất biến hoặc không hỗ trợ xóa một record riêng. Hãy hạn chế quyền, revoke credential và ghi rõ ngày hết retention thay vì tuyên bố đã xóa toàn bộ khi chưa xác minh.

### 6.8. Exposure map

Một bảng exposure map giúp theo dõi:

| Source | Audience | Copies/downstream | Containment action | Owner |
| --- | --- | --- | --- | --- |
| Git repository | Repo collaborators | Forks, clones, PR refs | Revoke credential; clean history per policy | Repo owner |
| CI logs | Project members | APM/export/artifact | Restrict logs; purge/redact where allowed | CI owner |
| Container registry | Registry readers | Mirrors, caches, deployed images | Revoke; replace image and restrict pull | Platform |
| Chat/ticket | Channel/assignees | Exports, notifications | Restrict/delete where permitted | Workspace owner |
| Backup/archive | Backup operators | DR copies | Access restriction and retention plan | Data owner |

## 7. Containment: ngăn credential tiếp tục được sử dụng

Containment cần chọn action đúng với credential semantics. Xóa secret khỏi nơi lộ có thể giảm truy cập trong tương lai nhưng không vô hiệu hóa bản sao đã bị tải xuống.

### 7.1. Thứ tự quyết định

1. Có thể revoke/disable credential ngay mà không ảnh hưởng shared consumers không?
2. Nếu không, có thể tách principal hoặc credential mới cho consumer hợp lệ trước không?
3. Có cần disable session/grant/token đã phát hành không?
4. Có thể giới hạn network/role/policy trong khi chuẩn bị replacement không?
5. Provider có delay, cache hoặc session hiện hữu cần xử lý không?
6. Ai có quyền quyết định outage chấp nhận được?

Nếu key/credential có thể bị attacker sử dụng, ưu tiên containment theo incident commander. Đừng kéo dài overlap chỉ để đạt zero downtime khi nó duy trì quyền truy cập trái phép.

### 7.2. Disable, revoke, rotate hay replace?

| Hành động | Khi dùng | Lưu ý |
| --- | --- | --- |
| **Disable** | Tạm khóa principal/key/account hoặc đường sử dụng | Có thể khôi phục nhưng cần biết provider semantics |
| **Revoke** | Vô hiệu hóa credential/token/certificate | Có thể không đóng session đã tồn tại |
| **Rotate** | Thay giá trị bằng version mới và chuyển consumer | Cần inventory, verification và retirement |
| **Replace** | Chuyển sang principal/identity/key mới | Thường cần update permissions và consumer |
| **Restrict** | Giảm scope/network/role trong khi điều tra | Không thay thế revoke nếu credential đã bị copy |
| **Terminate sessions** | Đóng session/token/connection đang hoạt động | Phụ thuộc provider và runtime |

### 7.3. Containment theo loại credential

**Database password**

- Disable login hoặc đổi password theo provider semantics.
- Terminate sessions nếu có nguy cơ misuse.
- Kiểm shared database user trước khi revoke.
- Tạo login mới riêng cho consumer hợp lệ.
- Kiểm connection pool và audit.

**API key/cloud access key**

- Disable key ID hoặc principal.
- Gỡ role/policy grants nếu cần.
- Revoke session/token đã phát sinh.
- Kiểm provider audit sau cutoff.
- Tạo key/identity mới với scope tối thiểu.

**OAuth client secret**

- Disable client credential hoặc client nếu cần.
- Revoke refresh grants/sessions/token theo semantics.
- Kiểm access token TTL và resource server cache.
- Tạo client credential mới hoặc chuyển workload identity.

**Private signing key**

- Chặn crypto operation hoặc disable key trong KMS/HSM.
- Ngừng producer ký bằng key bị ảnh hưởng.
- Đánh giá token/artifact đã ký.
- Phát hành keypair mới và cập nhật verifier theo incident policy.

**TLS/mTLS certificate**

- Revoke leaf certificate nếu cần.
- Chặn identity registration/trust mapping.
- Thay keypair và certificate.
- Kiểm peer revocation semantics, session và connection.

**Workload identity**

- Disable principal/registration/trust condition.
- Ngăn cấp token/SVID mới.
- Revoke session hoặc giảm scope.
- Xác minh peer không còn chấp nhận identity cũ.

### 7.4. Containment không được tạo thêm rò rỉ

- Không paste credential vào lệnh, ticket hoặc chat.
- Không in provider response để kiểm tra.
- Không export private key để “lưu bằng chứng”.
- Không gửi debug bundle chứa environment hoặc headers.
- Dùng credential references, key IDs, serials và operation IDs.
- Dùng secure channel được phê duyệt cho thao tác đặc quyền.

### 7.5. Khi credential dùng chung

Nếu một credential đang được nhiều service sử dụng:

1. Xác định consumers và owners.
2. Đánh giá có thể tách credential riêng nhanh không.
3. Nếu compromise nghiêm trọng, incident commander quyết định revoke shared credential và chấp nhận impact.
4. Nếu chưa thể revoke, giảm scope/network, chặn nguồn rủi ro và đặt deadline ngắn.
5. Tạo replacement cho consumer hợp lệ.
6. Xác minh old credential bị từ chối.

Không để “shared” trở thành lý do giữ credential bị compromise hoạt động vô thời hạn.

## 8. Điều tra hoạt động và bảo toàn bằng chứng

Investigation cần xác định credential có bị sử dụng hay không, những hành động nào đã xảy ra và dữ liệu nào có thể bị truy cập. Thu thập đủ bằng chứng nhưng tránh sao chép giá trị secret.

### 8.1. Nguồn bằng chứng

- Secret manager access audit và version history.
- Cloud IAM/API audit và key usage.
- Database authentication/connection logs.
- OAuth issuer, token issuance, grant/revocation events.
- KMS/HSM signing/decrypt operations.
- Certificate issuance/revocation records.
- Git hosting access, clone, fork và download metadata.
- CI job, runner, artifact và deployment events.
- Container registry pulls và image digest.
- Network, gateway, DNS và service mesh logs.
- EDR/endpoint telemetry theo quy trình được phép.

### 8.2. Câu hỏi điều tra

- Ai truy cập vị trí lộ và vào thời điểm nào?
- Credential có được tải, clone hoặc export không?
- Có authentication thành công ngoài pattern dự kiến không?
- Có thay đổi IAM, tạo user/token/key mới hoặc sửa trust policy không?
- Có dữ liệu được đọc, export, xóa hoặc thay đổi không?
- Có persistence mechanism hoặc secondary credential không?
- Có service/environment khác dùng cùng credential không?
- Provider logs có khoảng trống, delay hoặc giới hạn retention không?

### 8.3. Bảo toàn evidence

- Ghi source, timestamp, timezone và collector.
- Lưu immutable event/export theo incident policy.
- Tạo checksum hoặc chain-of-custody metadata nếu cần.
- Giới hạn người truy cập evidence.
- Ghi thao tác thu thập và mọi transformation.
- Tách raw evidence khỏi summary dùng để chia sẻ rộng.
- Không sửa log gốc để che finding.

### 8.4. Không đưa matched secret vào evidence package

Evidence thường chỉ cần:

- Finding ID và detector/source.
- File/object reference và vị trí.
- Credential type và provider/account.
- Fingerprint an toàn nếu policy cho phép, không phải hash password tùy tiện.
- Principal, permission và exposure timeline.
- Provider action/reference và audit events.

Nếu cần giữ mẫu để phân tích forensic, dùng quy trình evidence vault chuyên biệt, encryption/access control và approval; không lưu trong incident ticket thông thường.

### 8.5. Phân biệt không có log với không có truy cập

Không thấy request không chứng minh credential chưa bị dùng. Có thể do:

- Audit chưa bật hoặc thiếu event.
- Provider log bị trễ hoặc sampling.
- Attacker chưa sử dụng credential.
- Credential được dùng qua session/token đã cấp trước.
- Source attribution không đủ.
- Log retention đã hết.

Incident report phải ghi rõ coverage và giới hạn bằng chứng.

## 9. Khôi phục dịch vụ bằng credential và identity mới

Sau containment, cần khôi phục dịch vụ với một trust path sạch. Không tái sử dụng credential bị nghi compromise hoặc chỉ khôi phục bản secret từ backup mà không xác minh nguồn gốc.

### 9.1. Recovery principles

- Tạo credential/key mới trong boundary tin cậy.
- Cấp quyền tối thiểu theo service/environment.
- Xác thực workload identity trước khi phân phối.
- Dùng secret manager, KMS/HSM hoặc runtime agent đã được kiểm soát.
- Cập nhật consumer theo cohort.
- Kiểm request/connection mới và provider-side identity.
- Giữ old credential bị revoke; không khôi phục nó để giải quyết outage.
- Đồng bộ catalog, inventory, audit và owner.

### 9.2. Recovery plan cần trả lời

1. Service nào phải phục hồi trước và tại sao?
2. Credential mới được cấp bởi provider nào?
3. Principal/permission nào được phép sử dụng?
4. Consumer nào cần cập nhật, restart hoặc reload?
5. Có dependency tới shared resource/partner không?
6. Bằng chứng nào cho thấy service dùng credential mới?
7. Có dữ liệu hoặc session nào cần reconcile?
8. Điều kiện nào cho phép đưa traffic trở lại?

### 9.3. Không mở lại traffic chỉ vì health endpoint trả 200

Health endpoint có thể không kiểm dependency nhạy cảm. Trước khi mở traffic, cần kiểm:

- Authentication với database/API/provider bằng credential mới.
- Authorization đúng service/tenant/resource.
- Readiness của mọi replica.
- Queue/worker có thể xử lý message đúng.
- Error rate, latency và retry backlog.
- Network, TLS/mTLS và trust chain.
- Không có credential cũ trong runtime configuration.

### 9.4. Khôi phục theo cohort

~~~mermaid
flowchart TD
    A[Issue replacement credential] --> B[Validate credential and permissions]
    B --> C[Update one canary consumer]
    C --> D[Verify new authentication]
    D --> E{Health and policy pass?}
    E -- No --> F[Stop rollout and investigate]
    E -- Yes --> G[Update next cohort]
    G --> H[Verify all consumers]
    H --> I[Restore traffic gradually]
    I --> J[Monitor and close recovery]
~~~

Canary phải đi qua đường xác thực thật. Không dùng một probe chạy bằng admin credential riêng để chứng minh application credential đã hoạt động.

## 10. Phục hồi theo loại credential

### 10.1. Database

- Tạo login mới hoặc password mới theo semantics của database.
- Cấp role tối thiểu, tránh copy quyền admin.
- Cập nhật secret binding và runtime.
- Tạo connection mới, kiểm database/schema và query cần thiết.
- Drain pool cũ và terminate session bị ảnh hưởng nếu cần.
- Kiểm replication, migration job, batch và DR.
- Xác minh credential cũ bị từ chối.

Nếu database user cũ dùng chung, tách principal cho service bị ảnh hưởng và consumer hợp lệ trước khi thay đổi rộng.

### 10.2. API key và cloud access

- Tạo key/principal mới với scope hẹp.
- Cập nhật workload, CI jobs và external connector.
- Kiểm provider audit theo key ID/principal mới.
- Kiểm resource policy và role assignment.
- Disable old key và revoke sessions.
- Thử negative authentication an toàn.

Nếu provider hỗ trợ workload identity federation, cân nhắc chuyển khỏi static access key trong recovery.

### 10.3. OAuth client và session

- Tạo client credential mới hoặc client registration mới.
- Cập nhật client instances và lấy token mới.
- Xử lý refresh grants, sessions và access token cũ theo provider semantics.
- Kiểm audience, issuer, scope và resource server validation.
- Xác minh client credential cũ không thể lấy token mới.
- Kiểm token đã phát hành có thể tiếp tục truy cập tới khi hết hạn hay không.

### 10.4. Certificate và workload identity

- Tạo keypair mới từ agent/KMS/HSM hoặc runtime boundary sạch.
- Cấp certificate đúng SAN/profile/issuer.
- Cập nhật trust/identity mapping ở peer.
- Reload certificate trên ingress/proxy/workload.
- Kiểm handshake mới và application authorization.
- Revoke certificate cũ và kiểm peer revocation semantics.
- Không rotate shared CA/root chỉ vì leaf certificate của một service bị lộ.

### 10.5. Signing key

- Tạo key version mới và bảo vệ operation trong KMS/HSM.
- Cập nhật verifier với public key mới theo incident plan.
- Ngừng producer ký bằng key cũ.
- Đánh giá token/artifact đã ký trong exposure window.
- Revoke/reject dữ liệu có nguy cơ giả mạo theo policy.
- Giữ public key metadata cần thiết cho forensic/validation hợp lệ.

### 10.6. Encryption key

- Xác định ciphertext/data key/wrapped key phụ thuộc.
- Nếu key bị compromise, đánh giá data exposure và re-encryption/rewrap.
- Không xóa key cũ trước khi dữ liệu cần giữ có thể được đọc hoặc đã chuyển.
- Giới hạn decrypt permission trong recovery.
- Kiểm backup, archive và DR.

## 11. Xử lý residual copies và hệ thống downstream

Sau khi credential bị revoke, các bản sao vẫn có thể tồn tại. Cần xử lý theo từng nơi, cân bằng security, evidence, retention và khả năng của nền tảng.

### 11.1. Git history

- Revoke credential trước khi rewrite history.
- Xác định repository, branches, tags, forks, mirrors và clones.
- Làm sạch history theo quy trình source control khi cần.
- Thông báo người dùng cần fetch/reclone hoặc xử lý local copies.
- Kiểm package/release/source archives.
- Giữ audit metadata và incident reference.

History rewrite không thể xóa clone của người khác hoặc bản export đã rời hệ thống. Không dùng nó thay cho revoke.

### 11.2. CI/CD logs và artifacts

- Restrict access ngay khi cần.
- Xác định job runs, logs, artifacts, caches và runner workspaces.
- Redact/purge theo capability và retention policy.
- Kiểm downstream export/APM/SIEM.
- Rebuild image/artifact nếu có secret trong layer.
- Revoke runner/deploy token nếu có nguy cơ.

Không xóa mọi CI logs một cách mù quáng nếu cần giữ bằng chứng hoặc audit; tách restricted evidence khỏi log hiển thị thông thường.

### 11.3. Container registry và deployment

- Xác định image digest/layers có chứa secret.
- Ngừng phát hành/pull image bị ảnh hưởng.
- Rebuild từ source sạch.
- Cập nhật deployment/manifest và registry references.
- Kiểm mirrors, caches, node image cache và running containers.
- Thu hồi credential bất kể image có được xóa hay không.

### 11.4. Logs, traces, metrics và workflow history

- Xác định log stores, trace backends, event stores và task history.
- Hạn chế query/export/retention access.
- Redact hoặc purge theo policy và capability.
- Kiểm alert, dashboard, saved search và notification.
- Xử lý backup/archive/vendor copies theo retention.
- Bổ sung filter/allowlist ở producer trước persistence.

### 11.5. Email/chat/ticket/vendor

- Xác định recipients, channels, attachments và forwarding.
- Yêu cầu xử lý bản sao qua quy trình nền tảng phù hợp.
- Hạn chế quyền truy cập và ngăn chia sẻ tiếp.
- Nếu vendor nhận credential, phối hợp xác nhận revoke/delete theo hợp đồng.
- Không gửi plaintext mới trong yêu cầu xử lý.

### 11.6. Backup và immutable storage

Nếu không thể sửa/xóa bản sao:

- Ghi rõ vị trí, owner và ngày hết retention.
- Giới hạn người có thể restore/read.
- Đảm bảo credential đã revoke ở provider.
- Khi restore, có quy trình không tái kích hoạt secret cũ.
- Giữ encryption key cần thiết theo data retention nhưng giới hạn decrypt permission.
- Ghi exception và risk acceptance.

### 11.7. Local workstation

Hướng dẫn developer xóa/refresh local copies qua kênh được quản lý; kiểm shell history, IDE config, local containers, clipboard/sync folders theo policy. Nếu thiết bị có dấu hiệu compromise, chuyển sang endpoint incident process thay vì yêu cầu tự xóa file rồi coi đã sạch.

## 12. Kiểm tra persistence và credential thứ cấp

Kẻ tấn công có thể dùng credential đầu tiên để tạo quyền truy cập mới. Vì vậy sau khi revoke secret ban đầu, cần tìm các thay đổi có thể duy trì persistence.

### 12.1. Các dấu hiệu cần kiểm

- IAM users, roles, policies hoặc access keys mới.
- OAuth app registrations, grants, refresh tokens và federation trust mới.
- SSH authorized keys và deploy keys.
- Database users, role grants, triggers hoặc scheduled jobs bất thường.
- KMS/HSM key versions, grants và signing operations.
- Certificate issuance/SAN hoặc workload registration bất thường.
- Webhooks, CI/CD runners, repository apps và pipeline modifications.
- Cloud resources, service accounts, snapshots hoặc export jobs mới.
- Network rules, DNS records và gateway routes thay đổi.

### 12.2. Phạm vi kiểm tra

Kiểm trong exposure window và một khoảng thời gian trước/sau phù hợp. Nếu credential có quyền admin, xem xét các action có thể tạo credential thứ cấp. Nếu chỉ có quyền đọc một resource, tập trung vào data access/export và downstream sharing.

### 12.3. Credential thứ cấp cần xử lý riêng

Không giả định revoke credential gốc sẽ tự vô hiệu hóa:

- Token được cấp từ client secret.
- Session được tạo bởi access key.
- SSH session đã mở.
- Database connection đã xác thực.
- Certificate/key mới được cấp từ CA.
- KMS grant hoặc signed artifact đã phát hành.

Mỗi loại có semantics riêng; cần xác minh issuer/provider và consumer.

## 13. Phục hồi quyền truy cập có kiểm soát

Sau containment, có thể cần cấp lại quyền để service hoạt động. Recovery không nên trả lại mọi quyền cũ một cách tự động.

### 13.1. Revalidate identity và owner

- Service/environment vẫn hợp lệ và có owner.
- Workload identity được cấp từ trust source sạch.
- Repository/pipeline/runner không còn bị kiểm soát bởi attacker.
- Runtime image/artifact được xác minh.
- Network path và endpoint đúng.
- Data/resource owner đồng ý quyền cần thiết.

Nếu chưa xác định được workload sạch, không đưa credential mới vào runtime cũ có thể đã bị compromise.

### 13.2. Cấp quyền tối thiểu

- Tạo principal/credential mới riêng cho service.
- Chỉ cấp actions/resources cần thiết.
- Giới hạn environment, audience, TTL và network scope.
- Dùng dynamic/short-lived credentials hoặc federation khi phù hợp.
- Tách read/write/admin và deploy/runtime identities.
- Bật audit và owner metadata.

### 13.3. Recovery không được tạo backdoor

Tránh:

- Dùng admin token tạm thời không expiry.
- Bật firewall rộng để service hoạt động lại.
- Tắt mTLS/hostname verification.
- Chia sẻ credential mới qua chat.
- Cấp một service account chung cho nhiều consumer.
- Giữ old credential active vì consumer chưa cập nhật.

Nếu phải có temporary exception, ghi scope, owner, expiry, approval và kế hoạch thu hồi.

### 13.4. Xác minh trước khi mở traffic

Checklist:

- Principal mới xác thực được.
- Authorization đúng resource/action.
- Old credential bị từ chối.
- Runtime dùng version/reference mới.
- Mọi replica/worker/job cần thiết đã cập nhật.
- Health/readiness và dependency checks đạt.
- Error rate/latency trong giới hạn.
- Không còn dấu hiệu persistence chưa xử lý.

## 14. Truyền thông trong incident

Thông tin rõ ràng giúp các nhóm phối hợp mà không làm lộ thêm dữ liệu hoặc gây hiểu nhầm về trạng thái.

### 14.1. Thông báo nội bộ ban đầu

Nên gồm:

- Incident ID và severity.
- Service/environment hoặc nhóm hệ thống bị ảnh hưởng.
- Loại credential ở mức khái quát.
- Hành động containment đang thực hiện.
- Tác động dịch vụ đã biết/chưa biết.
- Người điều phối và kênh cập nhật.
- Hướng dẫn không sao chép/chia sẻ credential.

Không nêu plaintext secret, raw token, private key, signed URL hoặc dữ liệu khách hàng không cần thiết.

### 14.2. Thông báo cho service owner/developer

Thông tin nên trả lời:

- Service nào cần hành động.
- Credential/binding reference nào bị ảnh hưởng.
- Consumer nào cần restart/reload/redeploy.
- Thời hạn và mức độ ưu tiên.
- Cách xác minh version mới.
- Owner hỗ trợ và correlation/incident ID.

Không gửi raw logs/stack trace để developer tự tìm secret.

### 14.3. Partner/customer notification

Việc thông báo bên ngoài phụ thuộc impact, hợp đồng, privacy/security policy và hướng dẫn pháp lý. Communications lead phối hợp legal/compliance để:

- Xác định nội dung đã xác minh.
- Phân biệt dữ kiện, giả thuyết và điều chưa biết.
- Mô tả ảnh hưởng và biện pháp đã thực hiện.
- Nêu hành động cần phía đối tác thực hiện.
- Tránh công bố chi tiết có thể hỗ trợ attacker.
- Ghi lại recipients và thời điểm gửi.

Không tự suy diễn nghĩa vụ thông báo pháp lý từ một finding; chuyển tới owner có thẩm quyền.

## 15. Runbook: credential xuất hiện trong Git repository

### 15.1. Tình huống

Developer vô tình commit một API token vào repository nội bộ. Pull request đã được mở và CI job đã chạy. Repository có nhiều collaborator, fork và mirror. Scanner phát hiện token sau vài giờ.

### 15.2. Các bước xử lý

1. Mở incident/finding và ghi repository, commit, branch, file path, credential type và owner.
2. Không copy token vào issue hoặc chat.
3. Xác định provider, principal, scope, expiry và mọi consumer.
4. Revoke/disable token tại provider; nếu cần cấp token mới cho service, làm qua secret manager.
5. Kiểm provider audit trong exposure window.
6. Xác định collaborator, fork, mirror, clone và CI artifacts có thể chứa commit.
7. Restrict repository/PR nếu cần; clean history theo quy trình sau containment.
8. Cập nhật consumer bằng token mới và xác minh request thực tế.
9. Kiểm token cũ bị từ chối.
10. Xử lý local copies/artifacts và ghi giới hạn không thể thu hồi clone ngoài tổ chức.
11. Sửa pipeline/template để secret scanning và credential injection được chuẩn hóa.

### 15.3. Bằng chứng cần có

- Provider credential ID đã revoked.
- Audit về hoạt động sử dụng token.
- Consumer list và version mới.
- Negative authentication test.
- Repository cleanup reference và audience assessment.
- Incident owner, timestamps và exception.

### 15.4. Tiêu chí đóng

Token cũ không còn hoạt động; service dùng token mới qua secure delivery; repository history và copies được xử lý theo policy; không có activity chưa giải thích; owner chấp nhận residual risk đã ghi rõ.

## 16. Runbook: private key xuất hiện trong container image

### 16.1. Tình huống

Một build image đã copy keystore chứa private key vào layer. Image được push tới registry và triển khai ở staging. Có thể image được mirror sang registry khác.

### 16.2. Các bước xử lý

1. Xác định image digest, layer, build job, registry và các deployment đang dùng.
2. Xác định certificate/key, purpose, issuer và quyền tương ứng.
3. Disable/revoke key/certificate hoặc key operation theo incident severity.
4. Xác định key đã được pull bởi principal/runner nào và có export/download không.
5. Tạo keypair/certificate mới trong runtime/KMS/HSM boundary sạch.
6. Build image mới không chứa key material.
7. Cập nhật deployment, kiểm endpoint và mọi replica.
8. Kiểm key cũ bị từ chối và old image không còn được sử dụng.
9. Restrict/delete image/mirror/cache theo retention và evidence policy.
10. Sửa Dockerfile/build context/scanner để ngăn tái diễn.

### 16.3. Lưu ý

Xóa image tag không đảm bảo layer đã bị xóa khỏi registry/mirror/cache. Private key có thể đã được copy ra ngoài. Phải xử lý key ở issuer/KMS và đánh giá mọi bản sao.

## 17. Runbook: cloud access key có hoạt động bất thường

### 17.1. Tình huống

Provider cảnh báo access key production gọi API từ một location/network khác thường và thực hiện thao tác liệt kê hoặc đọc resource ngoài pattern. Key được dùng bởi một CI deployment job.

### 17.2. Containment

- Mở incident High/Critical theo quyền và dữ liệu có thể truy cập.
- Xác định key ID, principal, role, policies và resource scope.
- Disable key hoặc principal theo incident decision.
- Revoke assumed-role sessions/token nếu provider hỗ trợ.
- Tạm dừng pipeline/runner có thể đã bị compromise.
- Hạn chế network/policy và ngăn credential phát hành lại.

### 17.3. Investigation

- Truy vấn provider audit theo key ID/principal.
- Kiểm IAM policy changes, users/roles/access keys mới.
- Kiểm storage, database, secret manager và KMS access.
- Kiểm export/download, snapshot và resource modifications.
- Kiểm runner logs/artifacts và source repository.
- Tìm persistence như new role trust, webhook hoặc scheduled job.

### 17.4. Recovery

- Tạo workload identity federation hoặc key mới với scope hẹp.
- Cập nhật CI pipeline và xác minh deploy operation.
- Kiểm old key bị từ chối.
- Rebuild runner nếu có dấu hiệu compromise.
- Kiểm các resource/permissions không còn cần.
- Theo dõi provider audit sau recovery.

## 18. Runbook: OAuth client secret hoặc refresh token bị lộ

### 18.1. Tình huống

Một OAuth client secret xuất hiện trong log. Client đã cấp access token và refresh token cho nhiều consumer.

### 18.2. Triage

- Xác định client ID, secret credential ID và grant types.
- Kiểm access token TTL, audience và scopes.
- Kiểm refresh token rotation/reuse detection semantics.
- Xác định resource servers và clients đang dùng.
- Kiểm token issuance/refresh events.

### 18.3. Containment

- Disable/revoke client secret.
- Revoke client grant/session hoặc refresh tokens theo provider.
- Nếu cần, disable client application.
- Kiểm resource server introspection/cache và token expiry.
- Thay credential hoặc chuyển workload identity.

### 18.4. Recovery and verification

- Consumer lấy token mới bằng credential mới.
- Kiểm issuer, audience, scope và resource access.
- Kiểm credential cũ không thể lấy token mới.
- Xác định access token cũ còn hiệu lực bao lâu và có thể revoke không.
- Theo dõi token issuance sau cutoff.

Không tuyên bố access đã bị chặn hoàn toàn nếu access token đã phát hành vẫn được resource server chấp nhận tới expiry và không có cơ chế revoke.

## 19. Runbook: certificate hoặc workload identity bị compromise

### 19.1. Tình huống

Private key mTLS của một workload có thể bị lấy khỏi container/host. Peer khác tin CA nội bộ và authorization policy dựa trên workload identity.

### 19.2. Containment

- Xác định SAN/URI identity, serial, issuer, key reference và mọi consumer.
- Ngừng cấp SVID/certificate cho registration bị ảnh hưởng.
- Revoke leaf certificate hoặc disable key operation theo incident plan.
- Gỡ identity registration/trust mapping nếu cần.
- Chặn peer authorization và đóng sessions/connections có nguy cơ.
- Kiểm issuance bất thường từ CA/identity provider.

### 19.3. Recovery

- Xác minh workload image/node/agent sạch.
- Tạo keypair mới từ agent/KMS/HSM boundary sạch.
- Cấp certificate mới đúng profile.
- Cập nhật peer trust/authorization nếu cần.
- Reload mọi replica và kiểm mTLS handshake.
- Xác minh certificate cũ không còn được chấp nhận.
- Kiểm audit về service calls trong exposure window.

### 19.4. Nếu CA/intermediate bị ảnh hưởng

Đây không còn là sự cố leaf certificate đơn lẻ. Escalate tới PKI/security authority để đánh giá trust anchor, toàn bộ certificate chain và quy trình CA rollover/emergency distrust. Không tự revoke root/intermediate dùng chung từ service-level automation.

## 20. Runbook: secret trong log, trace hoặc workflow history

### 20.1. Tình huống

Provider response chứa credential được ghi vào workflow task history và xuất sang APM. UI chỉ che giá trị, nhưng backend có thể còn plaintext.

### 20.2. Xử lý

1. Xác định event, workflow operation, provider, sink và downstream exports.
2. Revoke/rotate credential nếu có khả năng đã bị truy cập ngoài scope.
3. Restrict log query/export và saved dashboards.
4. Kiểm trace, task history, retry/DLQ, backup và vendor copies.
5. Giữ evidence theo incident process.
6. Redact/purge nơi được phép theo retention.
7. Sửa provider adapter/step schema để project metadata-only output.
8. Kiểm thử marker giả trên mọi sink.
9. Xác minh service dùng credential mới và old access bị từ chối.

Không chỉ sửa UI hoặc thêm masking ở cuối collector. Cần ngăn raw response được persistence ngay từ producer.

## 21. Recovery verification và điều kiện đóng incident

Một incident có thể được containment nhưng chưa recovery; hoặc service hoạt động lại nhưng residual copies chưa xử lý. Cần tiêu chí riêng cho từng workstream.

### 21.1. Containment complete

- Credential bị ảnh hưởng đã disable/revoke hoặc có mitigation được phê duyệt.
- Session/grant/token liên quan đã xử lý theo semantics.
- Đường phát tán tiếp đã bị hạn chế.
- Persistence risk đã được kiểm tra ở mức phù hợp.
- Owner và incident commander xác nhận scope tạm thời.

### 21.2. Service recovery complete

- Workload sạch và identity mới được xác thực.
- Credential mới có scope đúng.
- Consumer/replica/job cần thiết đã cập nhật.
- Provider xác nhận authentication mới.
- Health/readiness, traffic và business checks đạt.
- Old credential bị từ chối hoặc residual validity được ghi rõ.

### 21.3. Data containment complete

- Source và downstream copies được lập bản đồ.
- Log/artifact/repository copies được xử lý theo policy.
- Backup/immutable copies có owner, access restriction và expiry.
- Vendor/partner copies được phối hợp.
- Không có plaintext secret trong incident ticket/summary thông thường.

### 21.4. Incident closure

- Timeline, decision log và evidence references hoàn chỉnh.
- Impact và giới hạn điều tra được mô tả.
- Credential/identity/resource inventory được cập nhật.
- Exception còn mở có owner/deadline.
- Root cause và corrective actions có người phụ trách.
- Monitoring và regression tests được bổ sung.
- Post-incident review được lên lịch hoặc hoàn thành theo policy.

Không đánh dấu incident closed chỉ vì credential đã revoke. Residual copies, token validity, service recovery và corrective actions cần trạng thái riêng.

## 22. Post-incident review và corrective actions

Mục tiêu post-incident review là hiểu hệ thống đã cho phép sự cố xảy ra và vì sao các kiểm soát không ngăn hoặc phát hiện sớm hơn. Tránh biến review thành tìm người để đổ lỗi.

### 22.1. Câu hỏi review

- Credential được tạo và phân phối qua đường nào?
- Vì sao nó xuất hiện ngoài boundary dự kiến?
- Ai có thể đọc bản ghi và trong bao lâu?
- Scanner/monitoring có phát hiện không; nếu có thì alert tới ai?
- Vì sao containment mất thời gian?
- Inventory có biết mọi consumer và owner không?
- Provider revoke semantics có được hiểu đúng không?
- Recovery có cần quyền tạm thời hoặc manual workaround không?
- Có residual copies hoặc persistence nào chưa xử lý?
- Test nào có thể phát hiện đường rò trước production?

### 22.2. Phân loại corrective action

| Nhóm | Ví dụ |
| --- | --- |
| Prevent | Workload identity, secret references, template guardrails, least privilege |
| Detect | Secret scanning, provider anomaly alerts, log marker tests |
| Respond | Runbook, owner map, revoke automation, break-glass |
| Recover | Replacement credential flow, canary rollout, consumer verification |
| Govern | Retention, vendor access, audit, ownership và approval |
| Learn | Tabletop, regression tests, SLO và post-incident review |

### 22.3. Action item cần có owner và đo được

Mỗi action cần:

- Mô tả nguyên nhân/điều kiện cần sửa.
- Owner chịu trách nhiệm.
- Priority và due date.
- Hệ thống/phạm vi ảnh hưởng.
- Acceptance criteria có thể kiểm.
- Dependency và blocker.
- Evidence khi hoàn tất.

Tránh action mơ hồ như “nhắc developer cẩn thận hơn”. Thay vào đó, ví dụ: “Template service mới không nhận credential literal; CI test thất bại nếu fixture marker xuất hiện trong image layer, log hoặc workflow output.”

## 23. Tích hợp incident response vào Internal Developer Platform

IDP có thể giảm thời gian xử lý sự cố nếu nó lưu ownership, dependency, credential references và consumer metadata từ lúc provision. Nếu các thông tin này chỉ được tìm khi incident xảy ra, containment và recovery sẽ chậm.

### 23.1. Vai trò của service catalog

Catalog nên cung cấp theo quyền:

- Service/environment owner và on-call.
- Resource/secret/certificate bindings.
- Workload identity và principal references.
- Consumer list và shared dependencies.
- Provider/issuer owner và support path.
- Rotation/decommission operation status.
- Incident reference và recovery state.

Catalog giữ metadata, không phải nơi chứa plaintext secret. Nếu một binding không có owner hoặc consumer mapping, cần phát hiện trước khi production.

### 23.2. Golden path tạo sẵn recovery metadata

Software template có thể tự động:

1. Đăng ký service owner và technical owner.
2. Tạo workload identity riêng cho environment.
3. Tạo secret/certificate bindings theo profile.
4. Gắn consumer references và delivery mode.
5. Đăng ký provider audit mapping.
6. Khai báo health/readiness verification.
7. Đăng ký rotation/revoke owner và support path.
8. Thêm runbook link và escalation route.

Khi có sự cố, platform có thể xác định nhanh service nào dùng credential và cách cập nhật.

### 23.3. Self-service incident actions

Developer có thể được phép:

- Báo finding hoặc mở incident request.
- Xem binding/reference và scope.
- Yêu cầu rotation theo profile.
- Trigger verification hoặc restart/reload theo policy.
- Xem trạng thái recovery và consumer coverage.

Các hành động như revoke production key, disable principal, đổi trust anchor hoặc thu hồi shared credential cần authorization/approval phù hợp. Không để UI ẩn nút trở thành lớp bảo vệ duy nhất; API phải enforce quyền.

### 23.4. Platform capabilities

| Capability | Hỗ trợ incident |
| --- | --- |
| Secret manager integration | Disable/revoke/rotate/version metadata |
| Identity provider | Revoke sessions, workload identity và grants |
| PKI integration | Revoke/reissue certificate, inspect chain |
| KMS/HSM integration | Disable key operations, audit usage |
| Runtime controller | Reload/restart/reconcile consumers |
| CI/CD integration | Pause pipeline, rotate deploy credentials, rebuild artifacts |
| Observability | Incident timeline, access anomalies và verification |
| Catalog | Owner, dependency, consumer và status |

### 23.5. Incident workflow API metadata-only

~~~yaml
incident:
  id: sec-incident-4812
  severity: high
  service_id: orders-api
  environment: production
  credential:
    binding_ref: orders-db-writer
    provider_credential_ref: db-login-v3
    type: database_login
  response:
    containment_state: revoked
    replacement_ref: db-login-v4
    consumer_state: verifying
    evidence_ref: audit-evt-9031
  owners:
    incident_commander: platform-security-oncall
    service_owner: orders-team
status: recovery_in_progress
~~~

Ví dụ chỉ chứa references và status. Không đặt password, token, private key hoặc raw provider response vào incident workflow state.

## 24. Tự động hóa response mà vẫn giữ quyền kiểm soát

Automation có thể thực hiện các bước lặp lại, nhưng cần tách detection, decision và privileged action. Không nên để một scanner tự động revoke mọi credential match mà không xác minh context.

### 24.1. Automation stages

~~~mermaid
flowchart TD
    A[Finding from scanner/provider/user] --> B[Normalize metadata]
    B --> C[Enrich service, owner, provider and consumers]
    C --> D[Classify severity and confidence]
    D --> E{Policy allows automated containment?}
    E -- Yes --> F[Execute scoped revoke/disable]
    E -- No --> G[Escalate for approval]
    F --> H[Record provider result and evidence]
    G --> H
    H --> I[Create recovery workflow]
    I --> J[Update consumers and verify]
    J --> K[Residual copy cleanup and closure]
~~~

### 24.2. Tự động hóa phù hợp

- Enrich finding với service/owner/credential reference.
- Tạo incident record và thông báo on-call.
- Restrict access tới log/artifact theo policy.
- Disable ephemeral token/preview identity khi scope chắc chắn.
- Trigger routine rotation cho credential chưa có dấu hiệu misuse.
- Pause pipeline đã lộ deploy credential.
- Thu thập provider audit metadata.
- Tạo verification tasks cho từng consumer.

### 24.3. Hành động cần review hoặc dual control

- Revoke shared production database credential.
- Disable cloud admin principal.
- Revoke CA/intermediate/trust anchor.
- Disable production signing key.
- Xóa data, backup hoặc archive.
- Thay đổi organization-wide trust policy.
- Thông báo khách hàng/đối tác theo nghĩa vụ pháp lý.

### 24.4. Idempotency và reconciliation

Incident automation phải an toàn khi retry:

- Mỗi incident/action có operation ID.
- Ghi provider resource reference và target generation.
- Dùng idempotency key nếu provider hỗ trợ.
- Timeout chuyển sang unknown/reconciling, không mặc định thất bại.
- Query provider state trước khi lặp revoke/rotate.
- Chặn hai workflow cùng thay một credential.
- Ghi actor, approval, timestamp và result.

Không dùng plaintext secret làm operation ID, idempotency key hoặc correlation ID.

### 24.5. Automation không được tự mở lại quyền

Sau containment, controller không nên tự re-enable credential cũ chỉ vì health check thất bại. Recovery phải tạo credential mới, kiểm identity/permissions và có approval phù hợp. Re-enable chỉ được phép nếu provider semantics, incident lead và bằng chứng cho thấy credential an toàn.

## 25. Metrics và SLO cho secret incident response

Đo số lượng secret findings đơn thuần không cho biết khả năng ứng phó. Cần đo thời gian từ phát hiện tới containment, từ containment tới recovery và tỷ lệ credential/consumer đã xác minh.

### 25.1. Chỉ số gợi ý

| Metric | Ý nghĩa |
| --- | --- |
| Time to acknowledge (TTA) | Thời gian từ finding tới owner/on-call xác nhận |
| Time to contain (TTC) | Thời gian từ detection tới credential/access được chặn |
| Time to revoke verified | Thời gian tới khi provider xác nhận old credential không còn được chấp nhận |
| Time to service recovery | Thời gian tới khi workload dùng identity mới và service health đạt |
| Consumer coverage | Consumer đã được xác minh / tổng consumer trong scope |
| Unknown consumer count | Số consumer chưa xác định owner/trạng thái |
| Residual copy backlog | Bản sao còn xử lý hoặc exception theo retention |
| Persistence findings | Credential/identity/policy thứ cấp được phát hiện |
| Repeat incident rate | Sự cố lặp lại do cùng root cause |
| Runbook success rate | Tỷ lệ action/runbook hoàn thành không cần workaround |

### 25.2. Tách containment và recovery SLO

Một incident có thể contain nhanh nhưng service recovery lâu do nhiều consumer. Đặt mục tiêu riêng:

- **Containment objective:** giảm khả năng credential bị lạm dụng.
- **Recovery objective:** khôi phục service bằng credential mới.
- **Evidence objective:** giữ đủ audit và exposure map.
- **Eradication objective:** xử lý residual copies/persistence theo policy.

Không gộp tất cả thành một MTTR duy nhất; nó che mất nơi quy trình chậm.

### 25.3. Phân nhóm metric

Theo dõi theo:

- Credential type và provider.
- Environment/criticality.
- Exposure source.
- Severity và confidence.
- Shared/private credential.
- Consumer delivery mode.
- Manual vs automated containment.

Không đưa secret value, password hash, token fingerprint hoặc personal data vào metric labels. Dùng incident ID, credential reference và reason code theo quyền.

### 25.4. Dashboard incident

Dashboard có thể hiển thị:

- Incidents đang mở theo severity/owner.
- Credentials cần revoke hoặc đã revoked.
- Consumer pending/verified.
- Service recovery status.
- Residual copy locations và retention deadline.
- Provider API/automation errors.
- Exceptions/approvals sắp hết hạn.
- Corrective actions overdue.

### 25.5. Đo độ sẵn sàng trước incident

- Tỷ lệ service có owner/on-call hợp lệ.
- Tỷ lệ binding có consumer inventory.
- Tỷ lệ credential có revoke method đã kiểm thử.
- Tỷ lệ workload có automated refresh/recovery.
- Tỷ lệ golden path có secret scanning và marker tests.
- Tỷ lệ runbook được diễn tập trong chu kỳ.

Các chỉ số này giúp phát hiện nợ vận hành trước khi sự cố xảy ra.

## 26. Mẫu runbook ngắn cho on-call

Runbook phải đủ ngắn để người trực bắt đầu hành động, đồng thời trỏ tới chi tiết phù hợp.

### 26.1. Khi nhận alert

1. Mở incident/finding và xác nhận owner.
2. Không copy secret vào chat/ticket.
3. Xác định credential type, provider, service/environment và severity.
4. Kiểm shared consumers và action có thể revoke.
5. Gọi security/incident commander theo severity.

### 26.2. Containment

1. Chọn disable/revoke/restrict/session termination.
2. Thực hiện tại provider có thẩm quyền.
3. Lưu operation ID/provider event reference.
4. Kiểm old credential bị từ chối.
5. Dừng đường phát tán tiếp.

### 26.3. Recovery

1. Xác minh workload/image/identity sạch.
2. Cấp credential mới với least privilege.
3. Cập nhật consumer theo cohort.
4. Kiểm auth thật, authorization và health.
5. Mở traffic dần.

### 26.4. Eradication and closure

1. Kiểm persistence và credential thứ cấp.
2. Xử lý Git/log/image/ticket/backup copies theo policy.
3. Cập nhật catalog/inventory/tombstone.
4. Ghi impact, evidence và residual risk.
5. Giao corrective actions và đóng incident theo criteria.

## 27. Workshop: tabletop exercise xử lý lộ bí mật

### 27.1. Bối cảnh

IDP cấp một service orders-api production từ golden path. Service dùng:

- Database password qua secret binding.
- Partner API key.
- Workload identity và mTLS certificate.
- Cloud role cho object storage.
- CI deploy identity.

Một scanner phát hiện token trong CI log. Sau đó provider báo access key có hoạt động bất thường. Team chưa biết log đã được export sang APM hay chưa; một batch job chạy mỗi tuần dùng chung database user.

### 27.2. Vai trò tabletop

- Incident commander.
- Security incident lead.
- orders-api service owner.
- Platform/IDP operator.
- Cloud/database provider owner.
- SRE/on-call.
- Communications/data owner.

### 27.3. Inject 1 — scanner finding

Scanner báo marker/token pattern trong CI log. Nhóm phải:

- Xác minh finding mà không copy value.
- Xác định repository/job/run, audience và downstream sinks.
- Xác định credential provider và permissions.
- Chọn severity và incident owner.
- Quyết định restrict log, pause pipeline hay revoke ngay.

### 27.4. Inject 2 — provider usage bất thường

Cloud provider ghi nhận key ID thực hiện API calls từ nguồn lạ. Nhóm phải:

- Contain key/principal và sessions.
- Kiểm IAM changes, resource access và persistence.
- Xác định CI runner có bị compromise không.
- Quyết định workload identity replacement.
- Ghi impact và evidence.

### 27.5. Inject 3 — shared database credential

Database user đang được orders-api và nightly batch dùng chung. Nhóm phải:

- Xác định owner và lịch batch.
- Tách principal hoặc quyết định revoke khẩn.
- Đánh giá service impact.
- Xác minh consumer sau khi cấp credential mới.
- Không để shared credential compromise tiếp tục hoạt động vô hạn.

### 27.6. Inject 4 — consumer không reload

Một Pod vẫn dùng credential cũ sau rollout. Nhóm phải:

- Phân biệt file delivered và process loaded.
- Kiểm connection pool và runtime generation.
- Dừng cohort nếu health/auth không đạt.
- Chọn restart/drain/recreate pool.
- Không mở traffic khi auth chưa được xác minh.

### 27.7. Inject 5 — residual copies

Image cũ và APM export có thể chứa credential. Nhóm phải:

- Lập exposure map.
- Restrict access và bảo toàn evidence.
- Rebuild image, xử lý mirrors/cache.
- Kiểm APM vendor retention/exports.
- Ghi bản sao không thể purge và expiry.

### 27.8. Đánh giá tabletop

Đánh giá:

- TTA/TTC và quyết định severity.
- Consumer discovery coverage.
- Chất lượng evidence và timeline.
- Old credential rejection proof.
- Service recovery và business checks.
- Residual copy handling.
- Clarity of owner/communication.
- Corrective action có owner và deadline.

## 28. Mẫu incident record metadata-only

~~~yaml
# Mẫu huấn luyện, không phải hồ sơ incident thật.
incident:
  id: sec-incident-4812
  severity: high
  detected_at: "2026-11-01T09:15:00Z"
  declared_at: "2026-11-01T09:22:00Z"
  commander: platform-security-oncall
scope:
  service_id: orders-api
  environment: production
  credential_type: cloud_access_key
  provider_credential_ref: cloud-key-17
  exposure_source: ci_job_log
containment:
  action: disable_credential
  provider_operation_ref: op-disable-918
  old_credential_rejected: verified
recovery:
  replacement_identity: orders-api-workload-federation
  consumer_coverage: 6_of_6
  service_health: verified
evidence:
  provider_audit_ref: audit-cloud-553
  log_source_ref: ci-run-902
  residual_copies:
    - apm-export-review
    - image-cache-review
communications:
  internal_notice_ref: notice-incident-4812
status: recovery_in_progress
~~~

Record này dùng references và status. Không đưa token, private key, raw request hoặc dữ liệu khách hàng vào incident object.

## 29. Câu hỏi tự kiểm tra

1. Exposure khác compromise và misuse như thế nào?
2. Vì sao xóa secret khỏi Git không làm credential mất hiệu lực?
3. Những yếu tố nào quyết định severity của secret exposure?
4. Ai nên làm incident commander và ai thực hiện revoke tại provider?
5. Khi nào nên disable ngay và khi nào cần tách consumer trước?
6. Vì sao provider-side audit cần được kiểm tra trong exposure window?
7. Những loại token/session nào có thể còn hiệu lực sau khi client secret bị revoke?
8. Vì sao một credential shared làm tăng blast radius và khó containment?
9. Làm thế nào bảo toàn evidence mà không sao chép plaintext secret?
10. Vì sao không thấy access log không chứng minh credential chưa bị sử dụng?
11. Cần xác minh những gì trước khi đưa traffic trở lại?
12. Vì sao health endpoint 200 chưa đủ chứng minh service đã recovery?
13. Làm thế nào phát hiện credential thứ cấp hoặc persistence?
14. Xử lý image layer, Git clone và backup khác nhau thế nào?
15. Khi nào cần giữ public key cũ sau signing key rotation?
16. Legal hold ảnh hưởng việc purge log và archive ra sao?
17. Vì sao cần tách containment SLO và service recovery SLO?
18. Những hành động nào cần dual control hoặc incident approval?
19. Làm thế nào để automation tránh revoke nhầm credential dùng chung?
20. Điều kiện nào chứng minh incident có thể đóng?

## 30. Checklist nghiệm thu secret exposure response

### 30.1. Detection và triage

- [ ] Finding có incident/finding ID, source, timestamp và owner.
- [ ] Credential type, provider, principal và environment được xác định.
- [ ] Severity dựa trên exposure, privileges, audience, validity và impact.
- [ ] Exposure window và mức độ tin cậy của bằng chứng được ghi.
- [ ] Shared consumers và secondary credentials được nhận diện.
- [ ] Incident commander và security/service owners đã được phân công.
- [ ] Privacy/legal/compliance được tham gia khi phù hợp.

### 30.2. Containment

- [ ] Credential bị disable/revoke/restrict theo provider semantics.
- [ ] Session, refresh token, grant, lease hoặc connection liên quan được xử lý.
- [ ] Shared credential có quyết định owner/impact rõ.
- [ ] Pipeline, workload hoặc đường phát tán bị giới hạn khi cần.
- [ ] Old credential bị từ chối hoặc residual validity được ghi rõ.
- [ ] Break-glass có scope, lý do, thời hạn và audit.
- [ ] Không copy plaintext secret vào chat, ticket, command history hoặc report.

### 30.3. Investigation và evidence

- [ ] Git, CI/CD, registry, logs, traces, workflow history, chat và backup đã được xem xét.
- [ ] Provider audit và identity activity trong exposure window đã được kiểm.
- [ ] Persistence/secondary credentials được điều tra theo quyền của credential.
- [ ] Evidence có source, timestamp, collector và access control.
- [ ] Raw evidence được tách khỏi summary chia sẻ rộng.
- [ ] Giới hạn log coverage/retention được ghi rõ.
- [ ] Không sửa/xóa evidence trái policy.

### 30.4. Recovery

- [ ] Workload/image/identity được xác minh sạch trước khi nhận credential mới.
- [ ] Replacement credential được tạo trong trusted boundary.
- [ ] Permission/scope tối thiểu và environment đúng.
- [ ] Consumer/replica/job đã cập nhật theo cohort.
- [ ] Runtime/provider xác nhận authentication mới.
- [ ] Authorization, health/readiness và business checks đạt.
- [ ] Old credential bị từ chối hoặc exception còn hiệu lực được ghi.
- [ ] Traffic được mở lại theo kế hoạch và giám sát.

### 30.5. Residual copies và communication

- [ ] Git history/forks/clones, image layers/mirrors, CI artifacts và local copies được đánh giá.
- [ ] Logs/traces/workflow history/downstream exports được hạn chế và xử lý theo policy.
- [ ] Backup/immutable copies có owner, access restriction và retention deadline.
- [ ] Vendor/partner recipients được phối hợp khi cần.
- [ ] Internal/service-owner notifications có scope và next action rõ.
- [ ] External notification được legal/compliance/communications owner xem xét.
- [ ] Không gửi raw debug bundle hoặc credential trong notification.

### 30.6. Closure và prevention

- [ ] Containment, recovery, data cleanup và evidence có trạng thái riêng.
- [ ] Service catalog/inventory/credential owner được cập nhật.
- [ ] Incident timeline và decision log hoàn chỉnh.
- [ ] Residual risk/exception có owner và deadline.
- [ ] Root cause và persistence findings được xử lý.
- [ ] Corrective actions có acceptance criteria và due date.
- [ ] Regression tests/marker tests và runbook đã được cập nhật.
- [ ] Post-incident review được thực hiện theo policy.

## 31. Kết luận ứng dụng

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, sự cố lộ bí mật là bài kiểm tra khả năng vận hành của toàn bộ chuỗi identity, secret manager, workload, provider và developer workflow. Một quy trình đáng tin bắt đầu bằng triage có căn cứ, xác định principal/permissions/consumers, containment tại nơi credential thực sự được xác thực, và bảo toàn evidence mà không phát tán thêm secret.

Recovery phải cấp credential hoặc identity mới trong boundary sạch, cập nhật consumer theo cohort, xác minh authentication/authorization thực tế và chỉ mở traffic khi service health đạt. Sau đó cần xử lý Git history, CI logs, image layers, workflow history, downstream exports, backup và các bản sao bên ngoài theo retention/legal policy. Provider audit, old credential rejection và consumer verification là bằng chứng quan trọng; một scanner finding đã đóng hoặc secret đã xóa khỏi UI không đủ để kết luận sự cố kết thúc.

IDP hỗ trợ response tốt khi service catalog có owner/dependency, template tạo identity và binding đúng chuẩn, self-service API có recovery actions được phân quyền, controller có idempotency/reconciliation, và observability đo được containment cùng recovery. **Mục tiêu là chặn quyền truy cập bị lộ, khôi phục dịch vụ bằng danh tính mới có kiểm soát và loại bỏ nguyên nhân khiến bí mật có thể bị phát tán.**
