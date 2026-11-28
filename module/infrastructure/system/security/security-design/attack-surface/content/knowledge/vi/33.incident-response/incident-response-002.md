# Publicly exposed secret

Publicly exposed secret là tình huống credential hoặc vật liệu xác thực nhạy cảm bị đưa ra một vị trí mà người không được phép có thể truy cập. Secret có thể là API key, access key, password, token, private key, certificate private key, database credential, signing key, webhook secret, cloud credential hoặc chuỗi kết nối chứa thông tin xác thực. Nơi lộ có thể là repository công khai, package hoặc container image, file cấu hình, log, ticket, paste site, tài liệu chia sẻ, artifact build, bucket công khai, website, ứng dụng client hoặc lịch sử commit.

Một secret bị lộ cần được coi là có khả năng đã bị sao chép. Xóa dòng chứa secret khỏi trang hiện tại không làm credential mất hiệu lực; bản sao có thể còn trong Git history, fork, cache, log, artifact, backup, search index hoặc hệ thống của bên thứ ba. Nếu secret vẫn có quyền truy cập, attacker có thể dùng nó để truy cập dữ liệu, gọi API, tạo workload, thay đổi cấu hình, phát hành phần mềm hoặc di chuyển sang hệ thống khác.

Xử lý cần kết hợp containment, bảo toàn evidence, xác định phạm vi, thu hồi hoặc xoay vòng credential, tìm mọi bản sao, đánh giá hành động đã xảy ra và kiểm tra sau remediation. Mục tiêu là làm credential cũ mất hiệu lực, giới hạn tác động của việc lộ, khôi phục trạng thái tin cậy và ngăn secret xuất hiện lại trong quy trình phát triển hoặc vận hành.

Bài học này trình bày cách nhận diện public exposure, phân loại secret, đánh giá blast radius, phối hợp incident response, revoke/rotate an toàn, xử lý Git và artifact, rà soát log và cloud, xác minh việc khắc phục và xây dựng kiểm soát phòng ngừa.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện các dạng secret và vị trí có thể bị công khai.
- Phân biệt secret exposure, credential misuse và credential compromise.
- Đánh giá mức độ rủi ro dựa trên loại credential, quyền, thời gian lộ và khả năng truy cập.
- Thực hiện containment và bảo toàn evidence theo quy trình incident response.
- Xác định owner, issuer, scope, audience, expiry và hệ thống sử dụng secret.
- Lập kế hoạch revoke hoặc rotate để giảm thời gian credential cũ còn hiệu lực.
- Tìm bản sao secret trong Git history, artifact, image, log, cache và hệ thống bên thứ ba.
- Điều tra dấu hiệu sử dụng trái phép và mở rộng phạm vi khi cần.
- Kiểm tra credential mới, workload và policy sau khi remediation.
- Thiết kế secret management, scanning, least privilege và prevention guardrail.

## 1. Publicly exposed secret là gì?

Secret là dữ liệu xác thực hoặc dữ liệu mật mà người nắm giữ có thể dùng để chứng minh danh tính, ký dữ liệu, giải mã hoặc được cấp quyền truy cập. Publicly exposed secret xảy ra khi giá trị đó xuất hiện ở nơi người không được phép có thể lấy được, trực tiếp hoặc qua bản sao.

Ví dụ:

- Cloud access key được commit vào repository public.
- API token xuất hiện trong JavaScript bundle hoặc mobile application.
- Database password được ghi trong log hoặc file cấu hình có quyền đọc công khai.
- Private SSH key được đính kèm vào issue hoặc tài liệu chia sẻ.
- Signing key nằm trong artifact build không được bảo vệ.
- Webhook secret được công khai trong tài liệu tích hợp.
- OAuth client secret xuất hiện trong source map.
- Kubernetes secret hoặc environment dump được lưu trong storage public.
- Backup chứa credential được chia sẻ sai quyền.
- Password hoặc recovery code được gửi qua kênh không phù hợp.

Secret không cần có tiền tố hoặc định dạng quen thuộc mới là nguy hiểm. Một URL kết nối, JSON blob, certificate bundle hoặc chuỗi có entropy cao có thể chứa thông tin xác thực.

## 2. Phân biệt exposure, misuse và compromise

Ba trạng thái có liên quan nhưng không đồng nghĩa.

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Exposed | Secret xuất hiện ở vị trí người không được phép có thể truy cập. | Contain exposure, xác định scope và đánh giá khả năng bị sao chép. |
| Misused | Có evidence secret được dùng ngoài mục đích hoặc bởi actor không hợp lệ. | Incident response, revoke, điều tra hoạt động và tác động. |
| Compromised | Có căn cứ cho thấy bí mật hoặc quyền kiểm soát đã bị người không được phép nắm giữ. | Xử lý như credential compromise, revoke/rotate và kiểm tra persistence. |
| Suspected | Chưa đủ evidence để kết luận, nhưng điều kiện exposure có thể đã xảy ra. | Giữ trạng thái điều tra, bảo toàn evidence và ưu tiên containment phù hợp. |

Một secret public trong repository có thể chưa có dấu hiệu bị sử dụng trái phép, nhưng vẫn phải coi là đã lộ cho tới khi chứng minh được khả năng truy cập và thời gian exposure rất hạn chế theo policy. Không chờ log xuất hiện hành vi bất thường mới bắt đầu revoke một credential có quyền cao.

## 3. Các loại secret thường gặp

| Loại | Ví dụ | Tác động nếu bị lộ |
|---|---|---|
| Cloud credential | Access key, service principal secret | Truy cập resource, tạo workload, thay đổi IAM. |
| API key | SaaS, payment, messaging, maps API | Gọi API, tiêu thụ quota hoặc truy cập dữ liệu. |
| User password | Tài khoản quản trị, database, service | Đăng nhập hoặc truy cập hệ thống. |
| OAuth token | Access token, refresh token | Thực hiện hành động theo scope và audience. |
| Private key | SSH, TLS, signing key | Xác thực, giải mã hoặc ký dữ liệu. |
| Database credential | Username/password, connection string | Đọc, sửa hoặc xóa dữ liệu. |
| Webhook secret | Shared signing secret | Giả mạo hoặc xác minh sai event. |
| Encryption key | Data encryption key, KMS material | Giải mã dữ liệu hoặc làm mất khả năng bảo vệ dữ liệu. |
| Recovery material | Recovery code, backup credential | Vượt qua quy trình khôi phục tài khoản. |
| Machine identity | Client certificate, workload token | Mạo danh service hoặc workload. |

Phân loại cần xét cả chức năng và quyền hiệu lực. Một API key chỉ đọc metadata có thể ít tác động hơn signing key phát hành firmware. Một credential hết hạn có thể vẫn cần điều tra nếu token đã được đổi thành credential dài hạn khác.

## 4. Những vị trí secret có thể bị công khai

Secret có thể xuất hiện ở nhiều lớp trong vòng đời phát triển và vận hành.

- Source repository, branch, tag, fork và Git history.
- Pull request, issue, code review, discussion và release note.
- CI/CD log, build output, test report và pipeline variable dump.
- Container image, image layer, package, binary và source map.
- Public bucket, object storage, backup, snapshot và export.
- Website, frontend bundle, mobile application và static asset.
- Application log, debug trace, crash dump và telemetry.
- Ticketing system, chat, email và tài liệu chia sẻ.
- Paste site, forum, public gist và search index.
- Vendor portal, support attachment và SaaS integration.
- Environment file, shell history, notebook và temporary file.
- Monitoring dashboard, alert payload và notification channel.
- Terraform state, deployment manifest và configuration archive.
- Kubernetes manifest, secret export và diagnostic bundle.

Rà soát phải theo dấu secret qua các bản sao và hệ thống downstream. Xóa khỏi nguồn gốc chỉ là một phần của remediation.

## 5. Vì sao secret bị lộ?

Nguyên nhân thường liên quan tới quy trình lưu trữ, chia sẻ, build và vận hành.

- Credential được hardcode trong source code hoặc config.
- Developer commit nhầm file environment.
- Secret được ghi vào log khi bật debug.
- CI/CD in biến môi trường hoặc command line.
- Build artifact chứa file cấu hình hoặc source map.
- Public bucket hoặc repository có quyền truy cập sai.
- Credential được chia sẻ qua chat, email hoặc ticket.
- Secret được tái sử dụng giữa development và production.
- Một key có scope quá rộng hoặc thời hạn quá dài.
- Secret không được rotate sau khi nhân sự hoặc vendor rời đi.
- Secret scanner không chạy trên branch, fork hoặc artifact.
- Quy trình incident không xác định mọi bản sao.
- Secret được đưa vào backup hoặc snapshot không được kiểm soát.
- Mobile/web client chứa credential vốn không thể giữ bí mật ở phía client.

Rà soát nguyên nhân gốc cần tìm vì sao secret được tạo, lưu, sử dụng và chia sẻ theo cách đó. Chỉ xóa một commit mà không sửa pipeline hoặc secret management sẽ khiến vấn đề tái diễn.

## 6. Phân loại mức độ nghiêm trọng

Ưu tiên xử lý dựa trên quyền và tác động tiềm năng, không chỉ dựa vào nơi phát hiện.

Các yếu tố:

- Loại secret và hệ thống phát hành.
- Scope, role, permission và audience.
- Có quyền production, admin, control plane hoặc dữ liệu nhạy cảm không.
- Secret còn hiệu lực hay đã hết hạn/revoke.
- Thời gian public exposure và khả năng truy cập của vị trí lộ.
- Có fork, mirror, cache, download hoặc clone không.
- Credential được tái sử dụng ở hệ thống khác không.
- Có audit log và telemetry để điều tra không.
- Có evidence misuse, token issuance hoặc data access không.
- Có thể revoke ngay hay cần chuyển đổi workload trước.
- Secret có thể dùng để ký hoặc giải mã dữ liệu dài hạn không.

Ma trận tham khảo:

| Mức | Ví dụ | Hướng xử lý |
|---|---|---|
| Critical | Root/admin cloud key, signing key production, private key truy cập hệ thống trọng yếu | Incident response khẩn cấp, revoke/rotate và đánh giá blast radius. |
| High | Production database credential, token đọc dữ liệu nhạy cảm, vendor remote access | Containment sớm, xác minh usage và rotate có điều phối. |
| Medium | API key giới hạn scope hoặc credential staging có network boundary | Revoke/rotate, kiểm tra reuse và môi trường liên quan. |
| Low | Credential test đã hết hạn, không còn quyền và có evidence xác minh | Ghi nhận, xác minh trạng thái và loại bỏ bản sao. |
| Unknown | Không rõ owner, quyền hoặc hiệu lực | Giữ trạng thái điều tra, xác định issuer và ưu tiên làm rõ. |

Nếu không xác định được scope hoặc trạng thái, không tự hạ mức rủi ro. Ghi rõ bất định và hành động thu thập bằng chứng.

## 7. Containment ban đầu

Khi phát hiện secret public, cần giảm khả năng tiếp tục truy cập và hạn chế bản sao mới.

Các bước ban đầu:

1. Ghi nhận URL, repository, artifact hoặc vị trí lộ và thời điểm phát hiện.
2. Xác định loại secret, issuer và owner nếu có thể mà không phát tán giá trị.
3. Hạn chế quyền truy cập tại nguồn public theo quy trình.
4. Bảo toàn evidence tối thiểu cần thiết trước khi thay đổi.
5. Thông báo incident/security owner theo quy trình nội bộ.
6. Xác định credential còn hiệu lực và quyền của nó.
7. Lập kế hoạch revoke/rotate phù hợp với mức độ khẩn cấp.
8. Tìm các bản sao đã biết và ngăn chia sẻ tiếp.
9. Theo dõi log xác thực và hoạt động bất thường.
10. Ghi timeline và người chịu trách nhiệm.

Không sao chép secret nguyên vẹn vào incident ticket, chat hoặc báo cáo. Dùng secret ID, fingerprint đã được phê duyệt, tên issuer hoặc reference tới kho evidence được kiểm soát.

## 8. Bảo toàn evidence trước khi dọn dẹp

Xóa nội dung public có thể làm mất một phần bằng chứng về vị trí, thời gian và phạm vi exposure. Tuy nhiên, không trì hoãn containment nguy cấp chỉ để thu thập quá nhiều dữ liệu.

Evidence cần cân bằng giữa preservation và containment:

- URL hoặc resource ID của nơi lộ.
- Repository, commit hash, branch, tag và thời điểm push.
- Artifact digest, image digest hoặc package version.
- Timestamp phát hiện và thời gian public access nếu biết.
- Permission/access setting tại thời điểm xác minh.
- Secret identifier hoặc issuer metadata, không cần giá trị rõ.
- Credential creation, rotation, expiry và revoke history.
- Authentication log, API audit và resource access log.
- CI/CD run ID, pipeline version và job metadata.
- Các bản sao đã tìm thấy và hệ thống liên quan.
- Hash của evidence đã thu thập nếu quy trình yêu cầu.

Giữ bản sao theo chain of custody và retention phù hợp. Redact secret trước khi chia sẻ cho nhóm không cần truy cập. Ghi rõ nguồn nào thiếu log hoặc không thể xác định thời điểm đầu tiên bị lộ.

## 9. Xác định issuer, owner và credential scope

Trước khi rotate, xác định chính xác secret thuộc hệ thống nào và được dùng ở đâu.

Thông tin cần thu thập:

- Secret ID, key ID, certificate serial hoặc token reference.
- Issuer, identity provider hoặc cloud account.
- Owner team và service/application.
- Scope, role, policy và permission boundary.
- Audience, subject, tenant và allowed resource.
- Expiry, last-used và rotation policy.
- Workload, job, pipeline hoặc vendor integration sử dụng.
- Môi trường và region.
- Secret manager reference và version.
- Credential có được tái sử dụng hoặc kế thừa từ template không.

Không xác định owner chỉ từ tên biến môi trường hoặc chuỗi prefix. Đối chiếu issuer metadata, secret manager, deployment manifest và audit log.

Nếu secret được dùng bởi nhiều service, tạo danh sách consumer trước khi rotate trừ trường hợp cần revoke ngay để chặn active abuse. Ghi rõ dependency chưa xác minh để không bỏ sót workload.

## 10. Revoke và rotate credential

Revoke làm credential cũ mất hiệu lực. Rotate tạo credential mới và chuyển workload hợp lệ sang dùng giá trị mới. Tùy loại secret, hai thao tác có thể diễn ra theo thứ tự khác nhau.

### 10.1. Khi cần revoke ngay

Ưu tiên revoke ngay theo quy trình khẩn cấp khi:

- Có evidence credential đang bị lạm dụng.
- Secret có quyền admin hoặc truy cập dữ liệu nhạy cảm.
- Private key hoặc signing key production bị public.
- Credential có thể tạo thêm identity hoặc cấp token.
- Không thể giới hạn exposure nhanh và an toàn.
- Chính sách incident yêu cầu thu hồi ngay.

Sau revoke, kiểm tra các workload hợp lệ bị ảnh hưởng và chuyển sang credential mới qua quy trình an toàn.

### 10.2. Khi cần rotation có điều phối

Với service credential đang phục vụ hệ thống, kế hoạch có thể gồm:

1. Tạo credential mới với scope tối thiểu.
2. Lưu vào secret manager được phê duyệt.
3. Cập nhật workload và pipeline theo thứ tự.
4. Xác minh service dùng credential mới.
5. Thu hồi credential cũ theo thời điểm đã duyệt.
6. Kiểm tra mọi replica, worker và scheduled job.
7. Theo dõi authentication failure và retry.
8. Xác nhận credential cũ không còn hiệu lực.

Không duy trì hai credential cùng quyền rộng lâu hơn cần thiết. Nếu active abuse đang diễn ra, containment và revoke có thể được ưu tiên hơn tính liên tục; phối hợp incident commander và service owner để quản lý outage.

## 11. Trình tự rotation theo loại secret

| Secret | Hành động chính | Điểm cần xác minh |
|---|---|---|
| Cloud access key | Disable/revoke key cũ, tạo key hoặc workload identity mới | Mọi account, role, region và workload consumer. |
| API key | Revoke hoặc regenerate tại issuer | Scope, quota, allowed origin/IP và downstream client. |
| Database password | Đổi credential, cập nhật secret store và connection pool | Replica, batch job, backup tool và connection string. |
| OAuth refresh token | Revoke token/grant hoặc session theo issuer | Token family, consent grant và app integration. |
| SSH private key | Remove public key tương ứng khỏi authorized trust, cấp key mới | Bastion, server, automation và known_hosts context. |
| TLS private key | Reissue certificate/key pair và thay ở endpoint | Chain, SAN, mTLS client, pinning và edge/origin. |
| Signing key | Rotate theo quy trình key management | Trust store, verifier, release pipeline và artifact signature. |
| Webhook secret | Tạo secret mới và cập nhật sender/receiver | Signature verification, retry queue và event replay. |
| Encryption key | Theo key management/crypto-shredding procedure | Khả năng giải mã dữ liệu, wrapped key và backup. |

Với encryption hoặc signing key, không thực hiện thay đổi tùy tiện. Cần xác định tác động tới dữ liệu đã mã hóa, chữ ký đã phát hành, client trust và khả năng xác minh artifact lịch sử.

## 12. Tìm bản sao trong Git và source control

Secret có thể còn trong commit cũ dù đã bị xóa khỏi file hiện tại.

Rà soát:

- Commit history và deleted file.
- Branch, tag, release và pull request.
- Fork, mirror và clone nội bộ.
- Public gist, issue, discussion và patch.
- CI checkout cache và source archive.
- Git bundle, backup và developer clone theo quy trình.
- Generated documentation và source map.

Lưu commit hash, repository ID và path để truy vết. Dùng secret scanning hoặc công cụ được duyệt để tìm fingerprint mà không in giá trị secret ra terminal hoặc log.

Rewrite history có thể giảm khả năng người khác tìm thấy secret trong repository hiện tại, nhưng không thu hồi credential đã lộ. Fork và clone có thể giữ bản cũ. Thực hiện history rewrite theo quy trình source control, phối hợp với owner và thông báo người dùng repository để tránh làm mất công việc hợp lệ.

## 13. Tìm bản sao trong artifact, image và package

Build artifact có thể giữ secret ngay cả khi source đã được sửa.

Kiểm tra:

- Container image layer và metadata.
- Package archive, wheel, jar, zip và installer.
- Binary, bundle, source map và static asset.
- Build output, test report và generated config.
- Release attachment và artifact registry.
- Mobile application package và embedded resource.
- VM image, machine image, snapshot và template.
- Cache build và mirror registry.
- SBOM hoặc provenance metadata nếu chứa thông tin nhạy cảm.

Nếu artifact public hoặc đang được triển khai, xác định digest, nơi tải và workload sử dụng. Rebuild artifact từ source sạch sau khi loại bỏ secret, phát hành version mới và ngăn deploy lại digest cũ.

Không chỉ xóa tag hoặc đổi tên package. Artifact cũ có thể vẫn truy cập bằng digest hoặc URL trực tiếp. Cần revoke quyền tải, quarantine hoặc purge theo policy và retention.

## 14. Tìm bản sao trong log, ticket và kênh trao đổi

Secret thường bị lộ qua diagnostic output hoặc chia sẻ tiện lợi.

Nguồn cần kiểm tra:

- Application log và debug trace.
- CI/CD job log và test output.
- Shell history, notebook và terminal capture theo quy trình.
- APM, tracing, error reporting và crash dump.
- Alert payload và notification channel.
- Issue tracker, code review và support ticket.
- Chat, email và file attachment.
- Shared document, spreadsheet và knowledge base.
- Customer support bundle và vendor portal.
- Monitoring dashboard và exported report.

Xác định retention, access permission, export và khả năng xóa/ẩn theo policy. Một số log cần giữ để điều tra; khi đó hạn chế quyền, redaction theo quy trình và ghi evidence thay vì xóa tùy tiện.

Không yêu cầu nhân viên gửi lại secret để chứng minh. Dùng secret reference, metadata và log đã redaction.

## 15. Kiểm tra cloud, storage và backup

Secret có thể nằm trong resource cloud không được quản lý hoặc đã bị chia sẻ công khai.

Rà soát:

- Public bucket/object và access policy.
- Snapshot, disk image và backup archive.
- Terraform state và deployment state.
- Environment variable dump và function configuration.
- Instance metadata hoặc diagnostic export.
- Secret manager replication và version history.
- KMS key policy, grants và wrapped key.
- Cloud audit log và resource access log.
- Cross-account sharing và external principal.
- CDN cache, static website và signed URL.

Nếu secret nằm trong backup hoặc snapshot, xác định có thể xóa bản sao theo retention hay cần giữ làm evidence. Revoke credential vẫn là hành động cốt lõi để làm mất hiệu lực; xóa file khỏi một bucket không thay thế revoke.

## 16. Kiểm tra frontend, mobile và client-side secret

Bất kỳ giá trị nào được phân phối tới browser hoặc thiết bị người dùng đều có thể bị người dùng hoặc phần mềm trên thiết bị quan sát. Không dùng secret server-side trong client bundle.

Rà soát:

- JavaScript bundle và source map.
- Mobile app package và resource.
- Local storage, IndexedDB và browser cache.
- URL query, fragment và redirect.
- Client configuration và feature flag.
- Public API key được nhúng có restriction hay không.
- Analytics event, crash report và telemetry.
- Browser extension hoặc plugin.
- Documentation và sample application.

Một số public identifier hoặc client key được thiết kế để xuất hiện ở client nhưng phải có restriction phù hợp, quota và monitoring. Phân biệt public key có kiểm soát với credential có quyền truy cập dữ liệu hoặc thực hiện hành động đặc quyền.

Nếu client cần truy cập backend, dùng flow phù hợp như user authentication, short-lived token, audience/scope hạn chế và server-side authorization. Không dựa vào việc obfuscate hoặc encode để bảo vệ secret.

## 17. Điều tra việc sử dụng trái phép

Sau khi xác định secret, rà soát xem credential có bị sử dụng trong khoảng thời gian exposure không.

Tìm:

- Authentication từ IP, ASN, region hoặc device bất thường.
- API call ngoài baseline hoặc ngoài giờ.
- Token issuance, role assumption và permission change.
- Resource mới, key mới, user mới hoặc policy mới.
- Data read, export, download hoặc deletion.
- Secret access từ workload không liên quan.
- Failed/successful login và MFA event.
- CI/CD deployment, build hoặc release bất thường.
- DNS, network egress và cloud control plane activity.
- Thay đổi webhook, OAuth consent hoặc callback.

Đối chiếu timestamp của secret exposure, credential issuance, log retention và revoke. Không kết luận không bị sử dụng chỉ vì không có log; hệ thống có thể không ghi đầy đủ hoặc log đã hết hạn.

Nếu có evidence misuse, mở rộng incident scope tới resource, identity và data path liên quan. Kiểm tra persistence và credential được tạo từ secret ban đầu.

## 18. Đánh giá blast radius

Một secret có thể cho phép truy cập nhiều tài nguyên hơn hệ thống nơi nó được phát hiện.

Lập bản đồ:

- Issuer và principal tương ứng.
- Permission, role, scope và policy attachment.
- Account, subscription, project và tenant.
- API, database, bucket và service có thể truy cập.
- Các token hoặc credential có thể được phát hành tiếp.
- Trust relationship và role assumption.
- Workload, pipeline và vendor sử dụng.
- Dữ liệu có thể đọc, sửa, export hoặc xóa.
- Các secret khác có thể được truy cập từ resource ban đầu.
- Backup, replica và recovery system liên quan.

Tạo sơ đồ blast radius theo quyền hiệu lực, không chỉ dựa trên tên role. Một role có policy condition hoặc permission boundary có thể khác với quyền thể hiện trong một file policy đơn lẻ.

Ưu tiên containment theo quyền cao nhất có thể đạt được và tác động lớn nhất. Ghi rõ phần chưa xác minh.

## 19. Secret rotation trong hệ thống phân tán

Một secret có thể được cache hoặc sử dụng bởi nhiều replica và tác vụ chạy không đồng thời.

Kiểm tra:

- Replica, pod, VM và serverless instance.
- Background worker, cron job và scheduled pipeline.
- Connection pool và long-lived session.
- Sidecar, init container và service mesh.
- Queue message hoặc retry payload.
- Regional deployment và disaster recovery.
- Local cache và secret refresh interval.
- CI/CD environment và deployment agent.
- Vendor integration và external client.

Sau rotation, xác minh từng consumer đã nhận credential mới. Token đã được phát hành trước thời điểm revoke có thể có vòng đời riêng; cần kiểm tra session/token revocation theo khả năng của issuer.

Nếu credential cũ vẫn được dùng sau rotation, xác định consumer bị bỏ sót hoặc nguồn secret cũ chưa được cập nhật. Không kéo dài credential cũ vô thời hạn để giữ tương thích.

## 20. Xử lý signing key và certificate private key

Signing key có thể ảnh hưởng đến niềm tin lâu dài của phần mềm, package, firmware, document hoặc token. Certificate private key có thể cho phép mạo danh endpoint hoặc giải mã một số luồng tùy cấu hình.

Cần:

- Xác định key ID, algorithm, usage và trust chain.
- Kiểm tra hệ thống và artifact được ký trong thời gian exposure.
- Xác định certificate serial, SAN, issuer và relying party.
- Revoke certificate hoặc thay key theo quy trình CA/KMS/HSM.
- Phát hành key/certificate mới và cập nhật trust store.
- Xem xét artifact đã ký bằng key cũ và chính sách chấp nhận.
- Kiểm tra pinning, mTLS, certificate renewal và backup.
- Lưu evidence về key version và thời điểm revoke.
- Đánh giá khả năng giả mạo hoặc thay đổi phần mềm.
- Phối hợp với downstream consumer và vendor khi cần.

Không xóa key material hoặc certificate record trước khi xác định yêu cầu điều tra và khả năng xác minh artifact lịch sử. Việc rotate signing key có thể cần quy trình trust transition và thông báo cho hệ thống tiêu thụ.

## 21. Làm sạch nguồn lộ và các bản sao

Sau containment và revoke/rotate, loại bỏ secret khỏi vị trí không được phép theo quy trình.

Hành động có thể gồm:

- Gỡ secret khỏi file hiện tại và thay bằng secret reference.
- Rewrite Git history khi được phê duyệt và có kế hoạch phối hợp.
- Rebuild artifact và image sạch.
- Quarantine hoặc purge artifact public theo retention.
- Redact log, ticket hoặc attachment theo policy.
- Thu hồi link chia sẻ và sửa quyền truy cập.
- Xóa cache hoặc static asset cũ khi có thể.
- Yêu cầu vendor xóa bản sao và cung cấp xác nhận nếu hợp đồng yêu cầu.
- Kiểm tra backup và snapshot theo retention/legal hold.
- Cập nhật documentation và sample code.

Thứ tự dọn dẹp cần bảo toàn evidence và tránh làm gián đoạn điều tra. Không xóa bản gốc có thể là evidence trước khi incident owner xác nhận. Không coi việc làm sạch bản sao là thay thế revoke credential.

## 22. Phòng ngừa bằng secret manager

Secret nên được lưu trong hệ thống quản lý chuyên dụng với quyền truy cập, audit, version và rotation policy.

Kiểm soát:

- Centralized secret manager hoặc vault được phê duyệt.
- Workload identity thay cho static credential khi có thể.
- Least privilege theo service, action và resource.
- Short-lived token và audience hạn chế.
- Automatic rotation cho loại credential hỗ trợ.
- Versioning và rollback có kiểm soát.
- Audit log cho read, write, rotate và revoke.
- Access review định kỳ.
- Separation giữa production và non-production.
- Không đưa secret vào source code hoặc image.
- Không truyền secret qua command line hoặc log nếu có cách an toàn hơn.
- Hạn chế secret retrieval từ developer workstation.
- Alert khi secret được đọc bởi workload hoặc principal bất thường.

Secret manager không tự động giải quyết mọi rủi ro. Nếu workload có quyền đọc toàn bộ vault, compromise của workload vẫn có thể làm lộ nhiều secret. Phân chia vault, path, role và policy theo service boundary.

## 23. Secret scanning và prevention trong SDLC

Secret scanning cần được triển khai ở nhiều điểm của vòng đời source và artifact.

Các lớp kiểm soát:

- Pre-commit hoặc local scanner.
- Pull request và branch protection.
- Repository full-history scan.
- CI/CD pipeline scan.
- Container image và package scan.
- Artifact registry scan.
- IaC/configuration scan.
- Public exposure monitoring theo scope được phép.
- Runtime log scanning với redaction.
- Secret manager audit và anomaly detection.

Khi scanner phát hiện secret:

1. Không in giá trị đầy đủ vào output.
2. Xác định loại, issuer và confidence.
3. Tạo finding có reference an toàn.
4. Gắn owner và SLA theo risk.
5. Revoke/rotate nếu credential thật đã lộ.
6. Làm sạch source và artifact.
7. Thêm regression test hoặc rule nếu cần.
8. Đóng finding sau khi xác minh.

Allowlist phải có lý do, scope và review date. Không allowlist toàn bộ file hoặc repository chỉ vì scanner có false positive.

## 24. Quy trình incident response cho publicly exposed secret

~~~mermaid
flowchart TD
    A[Detect exposed secret] --> B[Preserve minimum evidence]
    B --> C[Identify issuer, owner and scope]
    C --> D{Active or high privilege?}
    D -->|Yes| E[Contain and revoke urgently]
    D -->|No| F[Plan controlled rotation]
    E --> G[Map consumers and blast radius]
    F --> G
    G --> H[Rotate and update workloads]
    H --> I[Search copies and investigate misuse]
    I --> J[Clean source, artifacts and logs]
    J --> K[Retest old credential and new workloads]
    K --> L[Update finding and prevention controls]
~~~

Quy trình chi tiết:

1. Detect: xác định vị trí và loại secret.
2. Preserve: ghi nhận evidence tối thiểu và bảo vệ bản gốc.
3. Identify: xác định issuer, owner, quyền và consumer.
4. Contain: giới hạn public access và revoke credential theo mức khẩn cấp.
5. Rotate: cấp credential mới và chuyển workload hợp lệ.
6. Investigate: rà soát usage, data access và persistence.
7. Eradicate copies: làm sạch Git, artifact, log và hệ thống chia sẻ.
8. Verify: kiểm tra credential cũ bị từ chối và workload mới hoạt động.
9. Recover: khôi phục chức năng và theo dõi lỗi.
10. Learn: cập nhật policy, scanning và ownership.

Nếu có dấu hiệu credential bị lạm dụng, phối hợp incident commander và mở rộng quy trình điều tra. Không giới hạn sự cố ở file chứa secret.

## 25. Kiểm thử sau remediation

Retest cần chứng minh cả credential cũ không còn hiệu lực và secret mới được sử dụng đúng cách.

Kiểm tra:

- Credential cũ bị revoke/disable tại issuer.
- Authentication hoặc API request dùng credential cũ bị từ chối.
- Token/session liên quan được revoke theo khả năng issuer.
- Mọi workload hợp lệ dùng credential mới.
- Các replica, worker, pipeline và region đã cập nhật.
- Scope của credential mới được giới hạn đúng.
- Secret không còn trong source hiện tại, artifact đang phát hành và log được rà soát.
- Git history/fork/cache đã được xử lý theo kế hoạch.
- Audit log không còn hoạt động bất thường.
- Application health và business workflow hoạt động.
- Detection rule phát hiện thử nghiệm secret exposure đúng cách.
- Evidence được redaction và gắn với finding.

Không ghi giá trị secret cũ hoặc mới trong test report. Dùng secret ID/version, issuer response, authentication result và log reference.

## 26. Kết quả và closure

| Kết quả | Ý nghĩa | Hành động |
|---|---|---|
| Contained | Nguồn public đã được hạn chế nhưng credential chưa chắc đã mất hiệu lực. | Tiếp tục revoke/rotate và kiểm tra bản sao. |
| Revoked | Credential cũ không còn được issuer chấp nhận. | Xác minh token/session và consumer. |
| Rotated | Credential mới đã được cấp và workload chuyển đổi. | Kiểm tra coverage và scope mới. |
| Partially remediated | Một số consumer hoặc bản sao chưa xử lý. | Giữ finding mở và theo dõi residual exposure. |
| Inconclusive | Không thể xác minh hiệu lực hoặc phạm vi. | Thu thập evidence và giữ trạng thái điều tra. |
| Closed | Credential cũ bị vô hiệu, consumer hợp lệ hoạt động và evidence đủ. | Đóng theo approval policy và theo dõi recurrence. |
| Reopened | Credential cũ còn hiệu lực hoặc secret tái xuất. | Mở lại incident/finding và đánh giá blast radius. |

Không đóng finding chỉ vì secret đã bị xóa khỏi trang public. Closure phải dựa trên hiệu lực revoke, xử lý consumer, bản sao quan trọng và kết quả điều tra.

## 27. Tình huống thực hành: cloud access key trong repository public

Một repository công khai chứa file cấu hình với cloud access key. Scanner phát hiện commit cách đây ba tuần. Repository hiện đã xóa file, nhưng key vẫn đang active và thuộc một principal có quyền đọc storage cùng tạo instance.

### Phân tích

- Xác định issuer, key ID, principal và policy hiệu lực.
- Kiểm tra repository, commit, fork, pull request và clone mirror.
- Xác định public visibility và thời gian file có thể tải.
- Kiểm tra authentication, API audit, storage access và resource creation trong khoảng exposure.
- Xác định workload hợp lệ có dùng key này không.
- Tìm key trong pipeline, environment, image và backup.

### Xử lý

1. Bảo toàn commit hash và evidence đã redaction.
2. Revoke key theo incident procedure.
3. Kiểm tra token/session hoặc credential dẫn xuất.
4. Tạo workload identity hoặc credential mới với scope tối thiểu.
5. Chuyển workload hợp lệ và xác minh mọi consumer.
6. Rà soát hoạt động của principal trong thời gian key bị lộ.
7. Làm sạch Git history theo quy trình và thông báo owner repository.
8. Quét artifact, fork và repository liên quan.
9. Thêm secret scanning vào pull request và full-history scan.
10. Retest key cũ bị từ chối và workload mới hoạt động.

Nếu audit log cho thấy principal tạo instance hoặc đọc dữ liệu ngoài baseline, mở rộng incident scope tới các resource và dữ liệu liên quan.

## 28. Tình huống thực hành: private key trong container image

Một private key được phát hiện trong layer của container image đã được đẩy lên registry public. Image tag đã bị xóa khỏi danh sách hiển thị, nhưng image digest vẫn có thể truy cập bằng URL đã biết. Một số production workload cũng đang chạy image này.

Cần thực hiện:

- Xác định image digest, tag, layer và thời điểm push.
- Xác định loại private key, issuer, certificate và endpoint sử dụng.
- Kiểm tra registry access log, image pull và workload inventory.
- Revoke/reissue certificate hoặc key theo trust model.
- Xây dựng image mới từ source sạch và xác minh không chứa key.
- Deploy image mới tới mọi replica, region và worker.
- Quarantine/purge image cũ theo retention và evidence policy.
- Kiểm tra backup, cache và registry mirror.
- Xác minh client trust, pinning và mTLS sau rotation.
- Theo dõi authentication bằng certificate cũ.

Không coi xóa tag là xóa image. Digest và mirror có thể giữ artifact cũ.

## 29. Checklist xử lý publicly exposed secret

### Phát hiện và phân loại

- [ ] Vị trí lộ, timestamp và source được ghi nhận.
- [ ] Secret được phân loại theo issuer, loại và quyền.
- [ ] Owner, consumer, scope và expiry được xác định.
- [ ] Public visibility, thời gian exposure và bản sao được đánh giá.
- [ ] Evidence được bảo toàn mà không phát tán giá trị secret.

### Containment và rotation

- [ ] Incident/security owner được thông báo theo quy trình.
- [ ] Credential cũ được revoke hoặc có kế hoạch rotation được duyệt.
- [ ] Token/session liên quan được xem xét.
- [ ] Credential mới có scope tối thiểu và được lưu trong secret manager.
- [ ] Mọi workload, replica, worker và pipeline đã chuyển đổi.
- [ ] Hoạt động sử dụng trái phép được điều tra.

### Làm sạch và xác minh

- [ ] Git history, fork, artifact và image được rà soát.
- [ ] Log, ticket, chat, backup và vendor copy được đánh giá.
- [ ] Credential cũ bị từ chối khi retest.
- [ ] Workload hợp lệ hoạt động với credential mới.
- [ ] Secret không còn trong artifact và source đang phát hành.
- [ ] Evidence được redaction và gắn với finding.
- [ ] Secret scanning, rotation và ownership control được cải thiện.

## 30. Những sai lầm thường gặp

**Chỉ xóa secret khỏi file hiện tại.** Git history, fork và artifact có thể còn bản sao. Revoke credential và tìm mọi nơi đã phát tán.

**Đợi có bằng chứng misuse mới revoke.** Credential public có thể đã được sao chép. Đánh giá quyền và thời gian lộ để containment kịp thời.

**Rotate nhưng quên consumer.** Worker hoặc region khác có thể tiếp tục dùng key cũ. Kiểm tra dependency và rollout đầy đủ.

**Tạo credential mới với quyền rộng tương đương.** Sự cố có thể lặp lại. Cấp scope tối thiểu và thời hạn phù hợp.

**Ghi secret vào ticket để tiện điều tra.** Ticket và notification có thể mở rộng exposure. Dùng reference an toàn và evidence đã redaction.

**Xóa log trước khi bảo toàn evidence.** Mất khả năng xác định usage và blast radius. Phối hợp preservation và redaction theo policy.

**Chỉ xóa tag image.** Digest hoặc mirror vẫn có thể tải được. Xác định artifact identity và xử lý các bản sao.

**Coi secret trong frontend là an toàn vì đã obfuscate.** Người dùng có thể quan sát client asset. Dùng public key có restriction hoặc flow xác thực server-side.

**Không kiểm tra token/session đã phát hành.** Revoke key có thể không tự vô hiệu mọi session. Xác minh cơ chế revoke của issuer.

**Không xử lý nguyên nhân gốc.** Secret tiếp tục được commit hoặc log. Thêm secret manager, scanning và guardrail vào SDLC.

## 31. Tiêu chí hoàn thành

Một incident publicly exposed secret chỉ nên được xem là đã xử lý khi có thể chứng minh:

- Secret và vị trí exposure được xác định bằng evidence.
- Issuer, owner, scope, audience và consumer đã được xác minh.
- Credential cũ đã bị revoke hoặc vô hiệu theo cơ chế của issuer.
- Token/session hoặc credential dẫn xuất đã được đánh giá.
- Workload hợp lệ đã chuyển sang credential mới với least privilege.
- Các replica, pipeline, worker và region trong scope đã được cập nhật.
- Hoạt động sử dụng trái phép và blast radius đã được điều tra.
- Git, artifact, image, log, backup và bản sao bên thứ ba đã được rà soát.
- Secret không còn trong source/artifact đang phát hành.
- Retest chứng minh credential cũ bị từ chối và workload mới hoạt động.
- Evidence được bảo toàn, redaction và liên kết với finding.
- Secret scanning, ownership, rotation và prevention guardrail được cải thiện.
- Residual risk và phần chưa xác minh có owner, thời hạn và kế hoạch xử lý.

Nếu chưa xác minh được credential cũ đã mất hiệu lực hoặc còn consumer chưa chuyển đổi, giữ finding mở. Việc xóa chuỗi secret khỏi nơi phát hiện không đủ để chứng minh rủi ro đã được loại bỏ.

## Thuật ngữ cần nhớ

- **Secret:** dữ liệu xác thực hoặc vật liệu mật dùng để xác minh, ký, giải mã hoặc cấp quyền.
- **Public exposure:** secret có thể được người không được phép truy cập.
- **Credential compromise:** credential hoặc quyền kiểm soát đã bị người không được phép nắm giữ.
- **Issuer:** hệ thống phát hành hoặc quản lý credential.
- **Scope:** tập hành động hoặc tài nguyên credential được phép truy cập.
- **Audience:** hệ thống hoặc dịch vụ mà token được phát hành để sử dụng.
- **Revoke:** làm credential hoặc token mất hiệu lực.
- **Rotate:** thay credential hiện tại bằng credential mới.
- **Blast radius:** phạm vi hệ thống, dữ liệu và quyền có thể bị ảnh hưởng.
- **Secret manager:** hệ thống lưu trữ, phân phối và quản lý vòng đời secret.
- **Git history:** lịch sử commit và thay đổi của repository.
- **Artifact:** sản phẩm build như package, binary, image hoặc release archive.
- **Workload identity:** danh tính được cấp cho ứng dụng hoặc workload.
- **Least privilege:** chỉ cấp quyền tối thiểu cần thiết.
- **Evidence preservation:** bảo toàn bằng chứng để phục vụ điều tra và kiểm toán.
- **Residual exposure:** bản sao hoặc đường truy cập còn tồn tại sau containment.

