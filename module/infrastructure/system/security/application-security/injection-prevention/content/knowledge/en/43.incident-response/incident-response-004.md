# Rotate exposed credential: quy trình thu hồi và thay thế thông tin xác thực bị lộ sau sự cố injection

Một lỗ hổng injection có thể không chỉ làm lộ dữ liệu nghiệp vụ. Nó còn có thể khiến **thông tin xác thực (credential)** xuất hiện trong log, HTML, phản hồi API, trace, tệp cấu hình, kết quả truy vấn, output của công cụ AI hoặc tài liệu do attacker đọc được. Nếu credential ấy vẫn còn hiệu lực, việc vá lỗ hổng gốc **không tự vô hiệu hóa** bản sao đã bị lộ. Người sở hữu bản sao có thể tiếp tục sử dụng quyền được cấp, ngay cả sau khi endpoint ban đầu đã được sửa.

**Rotate exposed credential** là quy trình xác định và giới hạn phạm vi thông tin xác thực bị lộ, **thu hồi hoặc vô hiệu hóa credential cũ, cấp credential mới khi cần, chuyển các workload hợp lệ sang credential mới và kiểm chứng rằng quyền truy cập trái phép đã bị chặn**. Đây là một phần của **Incident response** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: SQL/NoSQL injection, OS command injection, LDAP/XPath, template injection, XSS và prompt injection đều có thể làm lộ secrets hoặc dẫn tới sử dụng credentials ngoài ý định.

> **Điểm quyết định:** Không chỉ “đổi chuỗi bí mật trong file cấu hình”. Phải biết credential thuộc principal nào, có quyền gì, còn được chấp nhận ở đâu, bên nào đang dùng và liệu bản cũ đã thực sự mất hiệu lực hay chưa. Trong sự cố bị khai thác đang diễn ra, **cô lập/thu hồi ngay có thể quan trọng hơn duy trì dịch vụ không gián đoạn**.

Bài này là tài liệu phòng vệ. Tên người dùng, máy chủ, đường dẫn và giá trị secret trong ví dụ đều là giả hoặc placeholder. Không thử dùng credential bị lộ trên dịch vụ không thuộc quyền kiểm soát; không đưa bí mật thật vào ticket, hội thoại, bài học hoặc log.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện credential exposure qua injection và phân biệt **bí mật đã bị đọc**, **quyền đã bị sử dụng** và **nghi ngờ chưa xác minh**.
- Phân loại API key, mật khẩu, session cookie, OAuth access/refresh token, cloud IAM key, database secret, service token, SSH key, TLS private key, JWT signing key và encryption key.
- Đánh giá phạm vi ảnh hưởng bằng principal, quyền, môi trường, tài nguyên, thời điểm, nơi lưu, bản sao và các downstream workloads.
- Quyết định thứ tự **containment → replacement → cutover → revocation → verification**, và khi nào phải **revoke ngay** thay vì chờ chuyển đổi êm.
- Thu thập bằng chứng tối thiểu mà không tiếp tục làm lộ credential.
- Phối hợp incident commander, security, application owner, IAM, SRE, đối tác và đội truyền thông theo trách nhiệm.
- Xây dependency map của nơi cấp secret, nơi lưu, nơi tiêu thụ và nơi kiểm tra quyền.
- Xử lý vòng đời credential trong Vault/secret manager/KMS, runtime environment, containers, CI/CD, developer devices và partner integrations.
- Hiểu những khác biệt của database password, API key, OAuth token, refresh token, JWT signing key và private key/certificate.
- Tránh tình trạng **credential mới đã deploy nhưng credential cũ vẫn hợp lệ** hoặc một instance cũ tiếp tục dùng secret bị lộ.
- Kiểm tra audit events, active sessions, issuance logs, access attempts và tác động của việc thay/thu hồi.
- Phân biệt rotation với **session invalidation**, **key rollover**, **password reset**, **reencryption**, **certificate reissue** và **remediation root cause**.
- Thiết kế automation an toàn, rollback không tái kích hoạt secret bị lộ, idempotency và health checks.
- Viết playbook, timeline, ma trận kiểm thử và điều kiện đóng incident dựa trên bằng chứng.
- Đề xuất phòng ngừa dài hạn: least privilege, short-lived credentials, identity-based access, DLP/redaction, injection prevention và monitoring.

## 2. Credential exposure trong bối cảnh injection

### 2.1. Exposure có thể xảy ra ở đâu?

Trong SQL injection, attacker có thể đọc bảng chứa secrets nếu DB role có quyền. Trong OS command injection hoặc SSTI, process có thể vô tình cung cấp environment variables, config files hoặc credentials của service account. Trong XSS, session-bearing data hoặc access token **nếu accessible bởi JavaScript** có thể bị đánh cắp; HttpOnly cookie giảm đường đọc trực tiếp nhưng không tự ngăn mọi hành động trái phép từ XSS.

Trong prompt injection, tài liệu hoặc tool response chưa tin cậy có thể dụ agent có công cụ gửi nội dung chứa secrets tới một destination ngoài quyền. **Không cần model tự “biết” mật khẩu** nếu tool handler đã được cấp quyền đọc file/token và cho phép xuất dữ liệu ra ngoài.

Ví dụ chuỗi rủi ro:

~~~mermaid
flowchart LR
    A["Untrusted input"] --> B["Injection at interpreter / tool"]
    B --> C["Unexpected data read / output"]
    C --> D["Credential disclosure"]
    D --> E["Credential reused outside original path"]
    E --> F["Unauthorized read/write/action"]
    G["Patch injection root cause"] -.-> B
    H["Revoke/rotate old credential"] -.-> E
    I["Least privilege + tool authorization"] -.-> C
~~~

Đường đứt nét cho thấy ba biện pháp khác nhau. Chỉ sửa input validation không nhất thiết chặn việc dùng một credential đã bị sao chép; chỉ thu hồi credential cũng không sửa injection sink.

### 2.2. Các mức xác nhận khác nhau

| Mức độ | Bằng chứng có thể có | Cách phản ứng |
| --- | --- | --- |
| Exposure confirmed | Secret đầy đủ xuất hiện trong dữ liệu attacker có thể đọc hoặc đã có bằng chứng rò | Giả định đã mất bí mật; containment/rotate theo loại |
| Misuse confirmed | Audit cho thấy hoạt động ngoài scope/chủ thể từ credential | Revoke nhanh, điều tra truy cập và tác động |
| Exposure likely | Debug response/log công khai có khả năng chứa token nhưng chưa lấy được nguyên văn | Ưu tiên theo impact; không chờ tuyệt đối chắc chắn mới bảo vệ |
| Exposure possible | Code path có thể trả secret nếu điều kiện nhất định | Xác minh reachability, access, khung thời gian và phòng vệ; có thể rotate trước khi đủ bằng chứng |
| False alarm/invalid | Chuỗi là placeholder, digest vô dụng hoặc token đã hết hiệu lực trước thời điểm sự cố | Ghi nhận evidence, không mô tả sai như key bị khai thác |

**Không dùng credential nghi bị lộ để tự đăng nhập thử** nhằm “kiểm chứng có còn chạy không” trên môi trường không được cấp phép. Dùng issuer/identity provider audit, secret metadata và phương tiện kiểm tra do chủ sở hữu cho phép.

### 2.3. Secret có thể bị lộ ngoài response HTTP

Các vị trí thường bị bỏ sót:

- Error pages hoặc raw exception từ ORM/query engine.
- Application logs, traces, APM, crash dumps.
- CI job output và artifacts.
- Container/pod environment hoặc file mount.
- Source control history, branch, commit, package artifact.
- Frontend bundle hoặc generated HTML.
- Document export, CSV, PDF, shared drive.
- Chatbot transcript, tool-call trace hoặc retrieved RAG chunks.
- Browser storage, clipboard và hỗ trợ khách hàng.
- Network proxy/cdn cache, webhook payload, job queue.
- Backups và snapshots có retention khác production.
- Third-party monitoring/analytics vendors.

**Rotation có thể làm mất hiệu lực secret**, nhưng các bản sao còn nằm trong logs, caches và backups vẫn cần xử lý theo chính sách retention/privacy, đặc biệt nếu có nội dung khác đi kèm như PII.

### 2.4. Không phải mọi “key” là credential

Một **public API identifier**, public key, request ID hoặc certificate public chain không tự là secret. Một encrypted ciphertext cũng có thể không sử dụng được nếu không có key và quyền giải mã; song sự cố có thể vẫn cần điều tra. Phân loại dựa trên **khả năng xác thực/ký/giải mã/ủy quyền thực tế**, không dựa vào tên biến chứa chữ key.

### 2.5. Credential exposure không luôn chứng minh dữ liệu đã bị dùng

Một bản sao có thể đã được xem, download hoặc ghi ra nơi khác mà không còn log đầy đủ. Điều tra cần phân biệt **scope of disclosure** với **confirmed malicious use**; tránh phát biểu “không có misuse” chỉ vì log không ghi nhận nếu visibility không đầy đủ.

## 3. Phân loại credential và hành động tương ứng

| Loại | Ví dụ quyền | Hành động cốt lõi | Cạm bẫy |
| --- | --- | --- | --- |
| Service API key | Gọi một dịch vụ | Tạo key mới, thay consumers, revoke key cũ | Không hỗ trợ hai keys song song |
| Database password | DB login | Đổi user/password hoặc dùng dual principals, ngắt connections cũ | Connection pools vẫn còn sessions |
| Cloud access key | IAM principal | Disable/revoke key cũ; thay workload identity/short-lived credentials | Quyền cloud có thể rất rộng |
| OAuth access token | Resource API | Revoke nếu provider hỗ trợ hoặc chờ expiry cùng restrictions | Token có thể tự đủ hiệu lực đến exp |
| OAuth refresh token | Mint access tokens | Revoke token/grant family, buộc reauthorize | Access tokens đã phát có thể còn hiệu lực |
| Session cookie/token | Session người dùng | Server-side session invalidation, revoke family hoặc signing key policy | Stateless sessions không thể “xóa” bằng DB row nếu không check |
| JWT signing key | Xác thực chữ ký | Key rollover, ngừng ký cũ, loại old verification key theo kế hoạch | Vô hiệu old key có thể logout nhiều users |
| SSH private key | Server/account access | Thu hồi public key trust, cấp keypair mới, kiểm tra authorized_keys và agents | Private key mới không có nghĩa public key cũ bị gỡ |
| TLS certificate private key | Kết thúc TLS | Reissue keypair/certificate, thay trust/deploy, revoke cert khi phù hợp | Revocation có giới hạn về kiểm tra phía client |
| Encryption key/DEK | Giải mã dữ liệu | Contain key use, rotate key, re-encrypt/re-wrap data khi cần | Không thể đơn giản đổi key rồi đọc ciphertext cũ |
| Password con người | Account login | Reset/force change, invalidate sessions, MFA, điều tra reuse | Không “rotate” mật khẩu bằng cách gửi plaintext mới qua email |
| Webhook signing secret | Xác minh event | Bật secret mới, cập nhật sender/receiver, tắt secret cũ | Overlap có thể cho phép forgery bằng old secret |
| Service-account credential | Tác vụ hệ thống | Revoke/replace identity, scopes, sessions, workload configs | Nhiều jobs/regions dùng chung secret |
| KMS signing key/credential | Ký hoặc truy KMS | Phân biệt key material với access token; đổi quyền/keys theo blast radius | Reencrypt/signature verification và recovery cần kế hoạch |

Một số công nghệ không cho **revoke access token** trực tiếp. Khi đó containment có thể cần denylist, ngắt refresh grants, giảm TTL, revoke subject/session, thay signing key hoặc đặt policy ở resource server. **Không tuyên bố “đã rotate” khi token cũ vẫn được chấp nhận ngoài thời gian/điều kiện cho phép.**

## 4. Triage: ưu tiên theo giá trị, quyền và khả năng bị sử dụng

### 4.1. Năm câu hỏi đầu tiên

1. Credential nào có thể đã lộ? Có định danh **key ID/fingerprint**, issuer, owner và version không?
2. Ai/điều gì có thể đọc nó? Có endpoint public hoặc phạm vi trong tenant không?
3. Credential có thể làm gì? Read-only hay admin, production hay test, có network/data egress không?
4. Nó còn hiệu lực không? Từ khi nào, hết hạn khi nào, đã từng dùng ngoài baseline chưa?
5. Có thể thu hồi ngay không? Ai bị ảnh hưởng, có dual-key/dual-principal hoặc emergency isolation không?

### 4.2. Gợi ý ma trận ưu tiên

| Quyền và exposure | Cách ưu tiên |
| --- | --- |
| Production admin/secret manager/cloud root-level; disclosure confirmed | Kích hoạt ứng phó khẩn cấp, containment/revoke ngay theo authority hiện hữu |
| Credential đang bị dùng trái phép | Chặn thực thi/revoke ngay; không đợi triển khai êm nếu làm tăng thiệt hại |
| Token read/write dữ liệu nhiều tenants | Đánh giá cao, cô lập resources và phối hợp điều tra disclosure |
| Key chỉ có một scope nhỏ và lifespan ngắn | Vẫn thu hồi nếu exposure xác nhận; có thể cutover có kế hoạch nếu không active misuse |
| Expired, disabled, không còn verifier nào chấp nhận | Xác minh trạng thái, impact lịch sử và lưu evidence |
| Key test nhưng có truy cập production qua trust chain | Không coi là low risk chỉ vì tên test |
| Bí mật chưa xác minh, xuất hiện trong public logs | Kiểm tra nhanh qua metadata/audit; có thể prophylactic revoke theo rủi ro |

Không gán điểm CVSS, thời gian SLA hoặc yêu cầu thông báo pháp lý cố định khi chưa có chính sách tổ chức/jurisdiction. Các yếu tố cần xem gồm **reachability, principal, privilege, persistence, data sensitivity, actual misuse, control effectiveness và khả năng audit**.

### 4.3. Khi nào không được chờ cutover êm?

Nếu có dấu hiệu **active abuse**, lộ quyền admin hoặc credential có thể gây tác động không thể đảo ngược, thường cần **disable/revoke old credential ngay, chặn egress hoặc tạm dừng affected integration**. Sau đó khôi phục chức năng bằng quyền mới. Quyết định do người được phân quyền ứng phó sự cố thực hiện và ghi lại.

Mô hình **create-new → deploy → revoke-old** thuận tiện khi hai credentials có thể tồn tại song song và old credential chưa bị active abuse; nó không phải quy tắc ưu tiên cao hơn containment.

### 4.4. Blast radius không chỉ là nơi secret được tìm thấy

Một API key bị thấy trong staging log có thể truy production nếu cùng credential được tái sử dụng. Một service principal có thể truy nhiều database, buckets, queues và downstream APIs. Điều tra phải đi theo **quyền hiện hữu và trust relationships**, không chỉ theo đường dẫn file đã bị lộ.

## 5. Vai trò, thẩm quyền và điều phối incident

### 5.1. Phân công tối thiểu

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident commander | Điều phối quyết định, timeline, mức ưu tiên và người phê duyệt |
| Security/IR analyst | Triage evidence, xác định blast radius, theo dõi misuse, đảm bảo evidence handling |
| Identity/secret owner | Thao tác issuer/identity provider, grant/revoke, audit và policy |
| Service/application owner | Thống kê consumers, rollout cấu hình mới, kiểm tra chức năng |
| SRE/platform | Container runtime, process restart, cache, network containment, monitoring |
| Data/privacy/legal | Đánh giá dữ liệu liên quan và các nghĩa vụ theo quy trình áp dụng |
| Vendor/partner owner | Phối hợp vòng đời credential liên tổ chức |
| Communications/customer operations | Thông báo theo quyết định, tránh vô tình công khai secret |
| Reviewer độc lập | Xác nhận old credential mất hiệu lực và root cause fix có evidence |

Trong đội nhỏ, một người có thể kiêm nhiệm nhiều vai trò, nhưng những thay đổi có mức rủi ro cao cần review/dual control khi chính sách yêu cầu.

### 5.2. Chỉ làm trong phạm vi được phép

Thu hồi credential có thể gây gián đoạn dịch vụ hoặc mất quyền truy cập. Người ứng phó phải có **đúng quyền và trách nhiệm đối với issuer/environment**. Với credential bên thứ ba, liên hệ owner/provider theo kênh đã xác thực thay vì tự thử token.

### 5.3. Tách kênh điều phối khỏi secret values

Ticket, chat incident và status update nên dùng:

~~~text
Incident: SEC-EXAMPLE-004
Credential: payment-gateway/service-api-key
Key ID/fingerprint: key-7f... (non-secret identifier)
Scope: production/payment-service
State: exposed -> disabled
Rotated version: secret-manager version vN (metadata only)
Owner: payment-service team
Evidence reference: restricted-case-archive-042
~~~

Không dán credential cũ/mới, token refresh hoặc private key trực tiếp vào ticket công khai. Nếu evidence thực sự cần chứa secret nguyên văn, dùng restricted evidence store, chặt về quyền truy cập, encryption, retention và audit.

### 5.4. Dòng thời gian có thể thay đổi trong quá trình điều tra

Ghi mốc bằng thời gian rõ múi giờ (UTC + offset hoặc chuẩn tổ chức):

- Earliest possible exposure.
- First confirmed leak observation.
- Incident declared.
- Containment applied.
- New credential issued.
- Consumers deployed.
- Old credential disabled/revoked.
- First failed old-key verification.
- Root cause patch deployed.
- Monitoring window closed.
- Incident closure và lessons learned.

Tách thời điểm xảy ra hành vi, thời điểm log được ghi và thời điểm analyst nhận thông tin; clocks/caches có thể lệch.

## 6. Thu thập và bảo vệ bằng chứng trước, trong và sau khi thu hồi

### 6.1. Bằng chứng nào cần giữ?

Tùy phạm vi và quyền, lưu **metadata có liên quan**:

- Source/endpoint hoặc commit/log/response nơi nghi leak.
- Credential ID/fingerprint (không phải credential value).
- Issuer, principal, scopes, creation/expiry/revocation metadata.
- Access logs từ identity provider và resource server.
- API invocation patterns, response status và resource IDs.
- Source IP/device/region khi được phép và có giá trị điều tra.
- Request correlation IDs và trace references đã redacted.
- Deploy/config version, container image digest và thời điểm thay đổi.
- Dữ liệu/tài nguyên có thể đã được đọc/ghi.
- Decision record: ai yêu cầu revoke, ai phê duyệt, vì sao và lúc nào.
- Hệ thống bị ảnh hưởng, các instances/caches có thể còn secret cũ.

Không cố thu thập toàn bộ data lake hay log bodies chỉ vì một key xuất hiện; giới hạn theo thời gian/phạm vi và chính sách privacy.

### 6.2. Tránh “điều tra làm lộ thêm”

Một anti-pattern là copy/paste token vào chat để hỏi “nó có dùng được không?” hoặc chạy thử credential trên một API thật ngoài quy trình. Mỗi thao tác như vậy tạo thêm bản sao, dấu vết và có thể tác động tới hệ thống.

Hướng an toàn:

- Dùng secret ID và issuer audit API được phép.
- So metadata/key fingerprint thay vì raw value.
- Dùng bản ghi hoạt động do hệ thống phát ra.
- Redact các screenshot/log samples trước khi chia sẻ rộng.
- Hạn chế người có quyền mở evidence chứa raw secrets.
- Đặt TTL/retention và xóa theo lịch sau incident theo policy.

### 6.3. Evidence và containment có thể diễn ra song song

Với active abuse, không giữ một credential sống chỉ vì cần thêm log. Thu thập bằng chứng tối thiểu có thể thực hiện **song song hoặc trước khi revoke chỉ khi không làm chậm containment đáng kể**.

Có thể chụp configuration version, quyền của principal và access logs, nhưng không để quy trình forensics trở thành lý do tạo thêm thời gian cho attacker.

### 6.4. Quyền truy evidence

Evidence store nên có:

- Role-limited access.
- Encryption at rest/in transit.
- Immutable logs/hash metadata khi workflow cho phép.
- Access audit.
- Restricted sharing.
- Retention/deletion schedule.
- Không public raw stack/credential trong ticket.
- Chain-of-custody nếu yêu cầu pháp lý/forensic.

Một hash của file evidence chứng minh integrity trong một quy trình có baseline đáng tin; nó không tự làm bằng chứng trở nên hợp pháp hoặc đầy đủ.

### 6.5. Đồng hồ và correlation

Một key bị lộ lúc 10:00, một system nhận event muộn và log dưới local time khác múi giờ, có thể làm timeline lệch. Chuẩn hóa timestamp, NTP/clock skew và ghi precision/uncertainty. Khi chưa biết **earliest exposure**, xác định khung thời gian theo các release/access events có bằng chứng.

## 7. Containment: chặn khả năng lạm dụng ngay cả trước khi có replacement

### 7.1. Containment và rotation khác nhau

**Containment** hạn chế việc secret bị dùng trái phép: disable key, revoke token, hạn chế IAM permissions, block egress, ngắt compromised session, tạm dừng endpoint/job. **Rotation** cấp và chuyển sang secret mới khi còn nghiệp vụ cần quyền truy cập.

Trong một số tình huống, **thu hồi là đủ**: credential không còn cần dùng hoặc được thay bằng workload identity không cần long-lived secret.

### 7.2. Các lựa chọn containment

| Hành động | Khi nào phù hợp | Điểm cần chú ý |
| --- | --- | --- |
| Disable/revoke credential | Exposure confirmed hoặc active misuse | Có thể làm gián đoạn consumers |
| Revoke OAuth grant/refresh family | Token family bị compromise | Access token còn sống tùy provider |
| Invalidate sessions | User session bị chiếm | Cache và stateless token acceptance |
| Restrict principal permissions | Chờ thay quyền, hạn chế blast radius | Không thay hoàn toàn revocation nếu credential vẫn nguy hiểm |
| Pause affected job/API route | Root cause vẫn có thể lộ thêm secrets | Có contingency/business impact |
| Restrict egress | Prompt injection/exfil path | Phải xử lý legitimate dependencies |
| Temporarily isolate workload | OS/SSTI compromise | Preserve minimal evidence và ownership |
| Rotate issuer signing key | Private signing key bị lộ | Blast radius lớn, token/cert trust impact |
| Change partner integration state | Key do vendor cấp | Phải phối hợp revoke tại issuer đúng |

### 7.3. Revoke tại nơi thực sự kiểm tra credential

Việc xóa một secret khỏi ứng dụng **không phải revocation**. Nếu provider vẫn chấp nhận key cũ, attacker vẫn có thể dùng nó.

Ví dụ:

~~~text
Application config: old key removed        [YES]
Secret manager:   old version marked stale [YES]
Issuer/API:       old key still accepted   [YES]  <-- Incident NOT contained
~~~

Phải tìm **verifier/issuer authoritative** và xác minh trạng thái old credential tại đó. Với self-contained tokens, cần xem verifier/denylist/signing-key trust và thời hạn còn hiệu lực.

### 7.4. Chặn tái lộ trước khi cấp secret mới

Nếu endpoint SQLi, SSTI, XSS hoặc tool workflow vẫn có thể đọc secret, cấp mới ngay vào cùng vị trí chỉ khiến **secret mới tiếp tục lộ**. Vì vậy containment cần:

- Tắt/giới hạn sink injection có thể đọc secrets.
- Giảm permissions của workload.
- Chặn đường export/log/output bất thường.
- Sửa/bảo vệ API trước khi đưa replacement khi có thể.
- Với emergency cutover, dùng secret storage ít lộ hơn và giám sát chặt.
- Ưu tiên credential có scope hẹp, TTL ngắn.

Không cần chờ bản vá hoàn chỉnh để disable credential đang bị lạm dụng; nhưng đừng mở lại route dễ lộ ngay sau khi thay key.

### 7.5. Đừng coi IP allowlist là thu hồi hoàn toàn

Một key bị lộ nhưng tạm chỉ dùng được qua IP/VPC nhất định vẫn là **credential đã mất bí mật**. Network restriction giúp giảm khả năng bị lạm dụng, không thay rotatation/revocation theo policy, đặc biệt nếu attacker đã ở trong network hoặc có SSRF pivot.

### 7.6. Compromised host và root cause sâu hơn

Nếu hệ điều hành/container/agent đã bị chiếm quyền, việc deploy secret mới vào cùng host có thể làm lộ lại ngay. Cần isolate/rebuild từ trusted artifact, kiểm tra persistence, cloud IAM session tokens, filesystem/CI artifacts và secrets được mount trước khi khôi phục.

**Thay credential trên một môi trường chưa đáng tin** không đảm bảo loại bỏ truy cập của attacker.

## 8. Vòng đời an toàn của rotation

### 8.1. Một state machine thay cho thao tác copy giá trị

~~~mermaid
stateDiagram-v2
    [*] --> Suspected
    Suspected --> Confirmed: Bằng chứng exposure/misuse
    Suspected --> ClosedFalseAlarm: Verified invalid/non-secret
    Confirmed --> Contained: Revoke/disable/restrict
    Confirmed --> ReplacementCreated: Dual-key safe path
    ReplacementCreated --> ConsumersUpdated: Deploy new version
    ConsumersUpdated --> OldRevoked: Revoke old issuer-side
    Contained --> ReplacementCreated: Restore business operation
    OldRevoked --> Verified: Check old invalid + new functional
    Verified --> RootCauseFixed: Injection path remediated
    RootCauseFixed --> Monitoring: Watch recurrence
    Monitoring --> Closed: Owner accepts evidence
    ClosedFalseAlarm --> [*]
    Closed --> [*]
~~~

Đây là mô hình khái niệm: khi active compromise, trạng thái **Contained** có thể đến trước ReplacementCreated. Không có một thứ tự duy nhất cho mọi provider.

### 8.2. Hai chiến lược cơ bản

**Zero/low-downtime rollover** khi issuer hỗ trợ hai credentials và không thấy active misuse:

1. Tạo secret mới với quyền tối thiểu.
2. Lưu vào secret manager có version.
3. Triển khai đến mọi consumers.
4. Xác minh các consumers dùng new credential.
5. Thu hồi old credential tại issuer.
6. Xác nhận old key không được chấp nhận.
7. Giám sát lỗi và điều tra misuse.

**Emergency revocation** khi old key đang bị khai thác hoặc quyền rất nhạy cảm:

1. Phê duyệt containment theo incident authority.
2. Disable/revoke key cũ ngay.
3. Cô lập affected services/permissions.
4. Cấp new credential trong môi trường được kiểm soát.
5. Khôi phục consumers từng phần và xác minh.
6. Điều tra các hoạt động trong cửa sổ exposure.

### 8.3. Rủi ro của dual-key overlap

Hai keys cùng hiệu lực có thể giúp migration, nhưng **old key vẫn là đường truy cập của attacker** trong suốt khoảng overlap. Cần:

- Có thời hạn rõ và ngắn phù hợp risk.
- Ghi và giám sát các use events của old key.
- Chặn overlap nếu active misuse.
- Không mở rộng quyền của old key trong cutover.
- Xác minh tất cả consumers trước khi revoke, nếu chọn đường ít downtime.
- Không khôi phục old key sau khi xác định đã lộ chỉ để rollback.

### 8.4. New credential cần khác gì old?

- Giá trị/keypair mới do issuer/provider hoặc CSPRNG được phê duyệt tạo.
- Key ID/version mới, có audit trace.
- Cùng hoặc **hẹp hơn** permissions cần thiết.
- TTL hợp lý/short-lived nếu backend hỗ trợ.
- Stored in secret manager, không trong source/env logs ngoài policy.
- Consumers được cấp access theo workload identity.
- Không dùng credential mới chung mọi môi trường nếu có thể.
- Không copy old secret rồi đổi prefix hoặc hash thành “new key”.

### 8.5. Nếu provider chỉ cho một key

Một số API không hỗ trợ hai keys đang active. Thứ tự có thể cần maintenance window hoặc temporary alternate identity:

- Chuẩn bị consumer config và fallback hợp lệ.
- Tạm dừng affected integration.
- Revoke/regenerate issuer-side.
- Thay tất cả consumers.
- Khởi động lại có kiểm soát, kiểm tra service.
- Tránh backup config chứa old secret tái được restore.

Trong active abuse, downtime là một tradeoff có thể bắt buộc. Không nên giữ old key sống vô hạn để “không ảnh hưởng uptime”.

### 8.6. Rotation thành công cần hai điều kiện

**Functionality:** Legitimate workload thực hiện được operations cần thiết bằng quyền mới.

**Security:** Old credential mất hiệu lực ở verifier/issuer và injection path không còn làm lộ/tiếp tục khai thác quyền.

Nếu chỉ đạt một trong hai, incident chưa có thể coi hoàn tất.

## 9. Secret inventory và dependency graph

### 9.1. Lập bản đồ secret từ issuer đến consumer

~~~mermaid
flowchart LR
 I["Issuer / IAM / partner"] --> V["Secret manager, version N"]
 V --> A["Web API pods"]
 V --> B["Worker queue consumers"]
 V --> C["Scheduled jobs"]
 V --> D["Deployment/bootstrap"]
 I --> R["Resource server verifier"]
 A --> R
 B --> R
 C --> R
 E["Old config/cache/artifact"] -.-> A
 E -.-> B
 F["Incident inventory + owner"] -.-> I
 F -.-> V
~~~

Secret có thể ở nhiều nơi: local config của batch job, container secrets mount, init containers, older deployment images, environment variables của process, serverless function revisions hoặc third-party integration settings.

### 9.2. Inventory tối thiểu

| Trường | Ý nghĩa |
| --- | --- |
| Credential logical name | Tên service có chủ sở hữu |
| Issuer/provider | Bên cấp và thu hồi thật |
| Key ID/version/fingerprint | Identifier không chứa raw secret |
| Principal / roles | Credential có quyền gì |
| Environments | Prod/staging/dev, regions, accounts |
| Consumers | Services, jobs, functions, integrations |
| Storage | Secret manager, vault, mounted files, legacy configs |
| Refresh mechanism | Static deploy, hot reload, rolling restart, sidecar |
| Expiry/TTL | Có thể chờ hết hạn hay không |
| Invalidation method | Revoke, disable, grant family, signing key trust |
| Audit source | Issuer logs, resource server, SIEM |
| Owner/approver | Ai có authority |
| Cutover evidence | Last-use old key và first-use new key |
| Root cause exposure | Route/log/file/agent policy liên quan |
| Rollback policy | Không tái bật key cũ bị lộ |

Không đưa raw secret vào inventory. Dùng secret references và version identifiers.

### 9.3. Các consumer ngoài đường HTTP chính

Một service vừa chạy web endpoint vừa có:

- Worker nhận queue.
- Cron/batch export.
- Serverless function ở region khác.
- Admin tool.
- Temporary migration job.
- Disaster recovery environment.
- Canary deployment phiên bản cũ.
- Data sync sang partner.
- Long-running TCP/DB connections.
- Local developer scripts có quyền production.

Nếu bỏ sót, sau revoke mới phát hiện batch job hỏng, hoặc tệ hơn old key tiếp tục được sử dụng từ consumer ẩn. Inventory phải đến từ secret-manager access logs, IAM audit và application owners, không chỉ static code search.

### 9.4. Data sources cũng chứa historical secrets

Secret có thể được lưu trong Git history, ticket, backups, build cache, S3 objects hoặc logs; sau khi revoke, vẫn cần quyết định **xóa, redact, hạn chế quyền hay giữ evidence** theo retention/forensic policy.

Việc force-push xóa commit không bảo đảm xóa mọi fork/cache; không dùng Git history cleanup thay revocation. Cân nhắc nội dung khác trong những bản ghi ấy có thể là PII.

### 9.5. Owner và trust domain

Một service dùng partner-provided API key có thể không trực tiếp revoke được. Cần liên hệ vendor bằng kênh đã được xác thực, ghi confirmation, effective time và key ID. Tránh gửi full secret để “chứng minh danh tính” cho người nhận không có quyền.

## 10. Secret manager, cấu hình và deployment an toàn

### 10.1. Secret manager là nguồn cấp, không tự là nơi xác thực

Secret manager lưu, version và phân phối credential. **Issuer/resource server** mới quyết định credential có hợp lệ không.

Một version đã bị đánh dấu deprecated trong vault vẫn có thể dùng bên ngoài nếu key provider chưa revoke. Ngược lại một key đã revoke tại issuer mà vẫn nằm ở process environment có thể gây 401 cho workload cho đến khi consumer được cập nhật.

### 10.2. Quy trình cấp mới có thể kiểm toán

Ví dụ lifecycle mang tính khái niệm:

~~~text
Authorized operator obtains incident approval
 -> issuer creates credential v2 with minimum privileges
 -> secret manager stores v2 under restricted path
 -> production workload identity granted read of v2
 -> deployment references v2 by version/alias
 -> health tests verify v2
 -> issuer disables v1
 -> audit proves v1 invalid
 -> old stored versions retired/retained per policy
~~~

Không chạy một lệnh “rotate” chung cho mọi provider mà không xem docs/behavior. Một số provider **đổi chỉ giá trị secret trong kho**, một số **tạo thêm credential**, số khác **thay principal** hoặc **rotate key material nhưng giữ alias**.

### 10.3. Hot reload hay restart?

| Cách consumer đọc secret | Vấn đề cần xác minh |
| --- | --- |
| Đọc một lần khi start | Phải restart/rollout từng instance |
| Poll secret manager định kỳ | Chờ refresh interval, xử lý stale cache |
| Mount file được cập nhật | Ứng dụng có reread file không, file permission/atomic update? |
| Sidecar/agent injector | Sidecar có cần signal/restart workload? |
| Environment variable | Process đang chạy không tự đổi env khi secret manager đổi |
| SDK credentials provider chain | Có cache token/credentials trong memory? |
| Long-lived DB connection | Session hiện hữu có thể không được re-auth ngay |
| Browser/mobile app | Không nên ship server secrets vào client; migration phức tạp nếu đã làm sai |

### 10.4. Không lộ secret qua deployment

- Không in secret bằng **echo** hoặc debug output.
- Không truyền qua command-line arguments có thể bị process listing ghi lại khi có giải pháp an toàn hơn.
- Không commit vào source control.
- Không đưa vào build artifacts/client bundles.
- Không gửi raw value trong ticket/PR descriptions.
- Không ghi private key vào analytics traces.
- Dùng workload identity đọc secret version ở runtime.
- Đặt RBAC/ACL và audit cho secret access.
- Không reuse production keys trong staging/dev.

### 10.5. Không dùng config rollback để hồi sinh credential cũ

Một rollback application image có thể mang **reference tới old secret version**. Nếu image cũ được deploy, nó có thể:

- Làm workload fail vì old key đã revoke.
- Gây retry storm.
- Kích hoạt cơ chế tự đọc từ local backup secret.
- Trong trường hợp issuer chưa revoke, **tái dùng key lộ**.

Thiết kế rollback hướng tới **cùng secret mới đã được cấp**, hoặc tạm dừng dịch vụ, không khôi phục key bị lộ.

### 10.6. Quy tắc giảm blast radius cho tương lai

Ưu tiên workload identity, managed identity, IAM roles hoặc short-lived dynamic credentials khi khả thi. Không phải mọi provider đều hỗ trợ, nhưng khi có, loại bỏ long-lived static secrets có thể giảm nhu cầu emergency rotation và tác động của một bản sao bị lộ.

## 11. Database credential bị lộ qua SQL/NoSQL injection

### 11.1. Phân biệt thông tin truy cập DB với dữ liệu DB

Một lỗ hổng SQL injection có thể tiết lộ rows, schema hoặc secrets đã lưu. Một **database connection password** có thể lộ qua config/log/stack/environment hoặc hệ quản lý secrets. Việc chứng minh SQL injection tồn tại không tự chứng minh DB password đã bị rò; cần bằng chứng về nơi có thể đọc.

Nếu password thực sự lộ, phải kiểm tra:
- DB host/network reachability từ bên ngoài và nội bộ.
- DB principal/role, schemas, grants và stored procedures.
- Connection pool và long-lived active sessions.
- Password reuse giữa databases/environments.
- Database read replicas, analytics/backup jobs.
- Audit về login, failed login, query spikes và data exports.

### 11.2. Thay password không tự chấm dứt mọi session

Nhiều database không tự ngắt **connections đã được xác thực trước đó** chỉ vì password thay đổi. Cần provider-specific controls để terminate sessions hoặc force reauthentication khi đánh giá rủi ro yêu cầu.

Với active misuse, chỉ đổi password mà để session attacker sống có thể chưa đủ containment.

### 11.3. Dual principal so với đổi tại chỗ

Nếu có thể, một chiến lược ít downtime:

~~~text
Old principal: report_reader_v1
New principal: report_reader_v2

Create new restricted principal/role
 -> grant only needed permissions
 -> store new secret securely
 -> deploy consumers
 -> verify new connections
 -> revoke/disable old principal
 -> terminate old sessions if needed
 -> monitor DB audit
~~~

Với một số hệ thống, việc tạo account mới không phù hợp vì quyền sở hữu objects, grants hoặc connection constraints; có thể phải rotate password in-place và restart/pool drain.

**Không để hai principal cùng quyền cao tồn tại lâu** chỉ vì deployment dễ.

### 11.4. Database access qua injection sink phải được vá riêng

Một service có DB password mới nhưng vẫn nối input vào SQL string thì attacker vẫn có thể khai thác dưới quyền mới. Remediation:

- Parameterized SQL values.
- SQL identifier allowlist.
- Least-privilege DB roles.
- Tenant scoping hoặc RLS khi phù hợp.
- Stored procedure/dynamic SQL review.
- Query limits và result redaction.
- Error handling không public SQL/stack.
- Regression tests cho data-to-query boundary.

### 11.5. DB readback test đúng phương pháp

Không đặt một password cũ và mới nguyên văn trong test output. Với môi trường test thuộc quyền, xác minh:
- New connection thành công qua new principal/secret.
- Old credential bị issuer/verifier từ chối sau revoke.
- Existing sessions được đóng theo kế hoạch.
- App pool không còn dùng old principal.
- Không có lỗ hổng injection tiếp tục đọc secrets.
- Monitoring không xuất hiện credential trong query logs.

## 12. API keys, OAuth grants và session tokens

### 12.1. API key và issuer

Với API key do provider cấp, thường có:
- Key ID.
- Secret value chỉ hiển thị lúc tạo.
- Environment, scopes, IP/referrer conditions.
- Expiry hoặc created_at.
- Last-used timestamp.
- Revoke/disable controls.

**Key ID/fingerprint** giúp nhận diện key cần thu hồi mà không phải truyền raw value. Không tạo một “key mới” bằng cách thêm suffix vào key cũ.

### 12.2. Access token và refresh token không giống nhau

**Access token:** Cho phép gọi resource API trong thời gian nhất định; có thể là opaque token cần introspection hoặc self-contained JWT.

**Refresh token:** Cho phép lấy access tokens mới; rò refresh token có thể kéo dài tác động hơn access token ngắn hạn.

Nếu refresh token bị lộ, thường cần revoke token/grant family, điều tra phát hành access tokens và xử lý clients/sessions liên quan. Provider có thể hỗ trợ refresh-token rotation với reuse detection, nhưng behavior phụ thuộc triển khai.

### 12.3. Revoke access token: có hoặc không có introspection

| Mô hình | Khả năng thu hồi thường gặp |
| --- | --- |
| Opaque token + central introspection | Có thể revoke/mark invalid tại issuer để verifier check |
| Stateless signed JWT được verifier tin tới exp | Không thể “xóa” bản sao token chỉ bằng thay DB row |
| JWT + denylist/session-version lookup | Có thể invalidate theo jti/sub/session version nếu verifier luôn kiểm tra |
| JWT signing key bị lộ | Cần key rollover và loại old verification trust, có tác động rộng |
| Short-lived access tokens | Giới hạn cửa sổ lộ nhưng không thay containment khi high-risk |

Không giả định một lệnh **logout** của frontend làm access token bị từ chối bởi mọi resource server.

### 12.4. Refresh-token rotation và reuse

Nếu provider phát refresh token mới sau mỗi lần refresh và invalidates token cũ, **reuse detection** có thể chỉ ra token family bị lộ. Nhưng cần xác minh:
- Chính sách grace period/concurrency.
- Family revocation behavior.
- Token binding (nếu có).
- Sessions khác cùng account.
- Back-end access tokens đã minted.
- Legitimate clients gặp race conditions khi refresh.

Không đánh đồng một refresh error từ mobile client với chứng cứ chắc chắn attacker đã dùng token.

### 12.5. User session cookie

Nếu session cookie bị lộ qua XSS/log/config:
- Xác định có HttpOnly, Secure, SameSite theo threat model.
- Invalidate server-side session ID khi có state store.
- Xử lý session store caches/replicas.
- Điều tra account sessions khác và step-up/MFA nếu cần.
- Nếu dùng stateless cookie, xem signing/encryption key, server check và session version.
- Tránh reset signing key toàn hệ thống nếu có phương án selective revocation phù hợp và đủ an toàn; nhưng high-impact key compromise có thể cần broad revoke.

Đổi tên cookie hoặc refresh browser không tự revoke session cũ.

### 12.6. OAuth client secret

Một **OAuth client secret** xác thực client với authorization server; nó khác access token của người dùng. Nếu bị lộ:
- Rotate secret ở client registration/issuer.
- Deploy new secret đến backends.
- Thu hồi old client secret theo provider.
- Xem redirect URI, grant types, scopes, token endpoint audit.
- Với confidential client/compromised environment, cân nhắc credentials khác bị lộ.
- Với public clients (SPA/mobile), đừng cố bảo vệ secret nhúng trong binary như thể đó là confidential secret.

### 12.7. Token introspection, clocks và caches

Một resource server có thể cache introspection “active=true” trong một thời gian. Khi revoke, cần biết **effective invalidation delay**, thời hạn cache, propagation và retry. Với cấp độ sự cố nghiêm trọng, giảm TTL hoặc purge cache theo chính sách có thể cần thiết.

Không nói “đã revoke lúc 12:00” đồng nghĩa “mọi verifier đã từ chối ngay 12:00” nếu chưa xác minh.

## 13. JWT signing keys, HMAC secrets và JWKS rollover

### 13.1. Ký token khác mã hóa token

JWT signing key chứng minh token do issuer phát; một key bị lộ có thể cho phép kẻ khác ký token được verifier chấp nhận nếu không có thêm ràng buộc. Thay password của database không giải quyết việc issuer private key bị compromise.

Một JWT được ký **không tự mã hóa payload**; thông tin nhạy cảm trong payload không nên dựa vào chữ ký để giữ bí mật.

### 13.2. Rollover an toàn khi chưa bị active abuse

Với hệ thống dùng asymmetric signatures và JWKS:

1. Sinh keypair mới trong KMS/HSM khi có thể.
2. Publish public verification key mới với **kid** mới.
3. Đảm bảo verifiers có thể fetch/cache public key mới.
4. Chuyển issuer sang ký token mới bằng key mới.
5. Chờ token cũ hợp lệ hết hạn theo chính sách nếu key cũ **không bị compromise**.
6. Loại old public key khỏi JWKS/trust set khi hết giai đoạn chấp nhận.
7. Kiểm tra mọi resource server và clients.

Đây là quy trình thông thường để duy trì continuity, **không phải lộ trình an toàn nếu old private key đã bị attacker kiểm soát**.

### 13.3. Khi signing key bị lộ

Nếu private signing key/secret HMAC bị lộ, giữ old public key trong trust set vẫn cho phép token giả mạo được ký bằng old private key được chấp nhận. Cần:

- Ưu tiên revoke old key trust sớm theo incident authority.
- Invalidate affected tokens/sessions khi cần.
- Rà soát token issuance và token IDs có thể giả mạo.
- Deploy new signing key và verifiers có khả năng nhận new key.
- Điều tra **kid selection**, algorithm allowlist và verifier configuration.
- Cân nhắc shutdown khẩn cấp auth path/maintenance nếu không thể chuyển ngay.
- Kiểm tra key đã bị copy đến đâu, gồm backups và dev environments.

Không chấp nhận bất kỳ **alg** nào do attacker chọn mà không có policy; verifier phải cấu hình allowed algorithms và issuer/audience/exp checks.

### 13.4. Khác biệt của HMAC và asymmetric signatures

Với HMAC shared secret, bất cứ verifier nào giữ secret cũng có thể có khả năng tạo MAC nếu không phân chia quyền. Vì vậy blast radius có thể rộng hơn so với asymmetric public-key verification. Rà soát issuer/verifier distribution trước khi rotate.

### 13.5. JWKS cache và propagation

Resource servers có thể cache JWKS theo HTTP caching/config. Một key đã gỡ tại issuer có thể vẫn được verifier chấp nhận trong cache. Phải đo và chủ động xử lý caching/refresh theo hệ thống thực.

Đừng tự đặt kỳ vọng “kid mới = old kid hết hiệu lực” khi verifier vẫn tin old key.

### 13.6. Kiểm thử sau rollover

- Token ký bằng new key được verifier chấp nhận.
- Token ký bằng old compromised key bị từ chối theo containment policy.
- Issuer/audience/algorithm/lifetime validations vẫn đúng.
- Không có client nào chấp nhận unknown kid/algorithm do input tự chọn.
- JWKS cache expiry/refresh được quan sát.
- Session revocation/reauth path hoạt động.
- Sự cố không tái lộ private key trong telemetry.

## 14. SSH keys, TLS private keys và machine identities

### 14.1. SSH private key compromise

Một SSH keypair có **private key** ở client và **public key** ở nơi cho phép truy cập, ví dụ authorized_keys hoặc certificate authority.

Thay private key trên máy client mà không **gỡ public key cũ khỏi trust/authorized_keys** có thể chưa ngăn attacker dùng bản sao private key.

Checklist:
- Kiểm tra authorized_keys/trust ở tất cả servers.
- Disable/revoke old public key/certificate authority trust theo policy.
- Issue new keypair, bảo vệ private key bằng agent/hardware keystore khi có thể.
- Đánh giá accounts, forced commands, port forwarding, sudo rights.
- Kiểm tra active SSH sessions/processes và persistence nếu có breach.
- Audit access logs và cloud instance/VM keys.
- Không phát private key mới qua chat/email không được bảo vệ.

### 14.2. TLS private key

Nếu TLS private key bị lộ:
- Generate keypair mới trong approved store/HSM nếu khả thi.
- Request reissued certificate gắn public key mới.
- Deploy cả certificate chain và private key mới.
- Đảm bảo service reload và session resumption/key caches phù hợp.
- Revoke compromised certificate qua CA theo chính sách.
- Xác minh endpoints/regions/CDN/load balancers đã thay.
- Đánh giá các trường hợp pinning/clients và rollover impact.

**Giới hạn:** Certificate revocation không được tất cả clients kiểm tra hoặc có propagation delay. Không dựa duy nhất vào CRL/OCSP để nói rằng private key cũ “không thể bị lạm dụng” trong mọi điều kiện.

### 14.3. Service mesh/mTLS identities

Các hệ thống service mesh thường tự cấp short-lived workload certificates. Nếu một workload identity/private key bị lộ:
- Invalidate/revoke/reissue theo CA/mesh policy.
- Quarantine workload bị compromise.
- Kiểm tra service account selectors, namespaces và trust domains.
- Đánh giá stale connections, cert caching và rotation timing.
- Tránh dùng chung certificate/private key cho nhiều tenants/namespaces.

### 14.4. Signature verification và artifacts lịch sử

Khi key ký code/artifact bị lộ, ngoài rotation cần xem:
- Attacker có thể tạo artifact giả đã ký không?
- Có verifiers vẫn tin key cũ cho releases mới không?
- Các chữ ký lịch sử có cần tiếp tục verify không?
- Có timestamping/attestation cho artifacts được tạo trước incident?
- CI/CD provenance và publish permissions cần thay đổi thế nào?

Không xóa trust của mọi artifact lịch sử một cách mù quáng nếu business yêu cầu xác minh nguồn gốc; phải thiết kế key revocation/validity periods và provenance policy rõ.

## 15. Passwords, account recovery và MFA

### 15.1. Password người dùng bị lộ

Nếu mật khẩu plaintext bị lộ qua log/XSS/phishing/app bug:
- Force password reset/change theo mức rủi ro.
- Invalidate sessions, refresh tokens và remembered devices nếu cần.
- Kiểm tra MFA/step-up và account takeover signals.
- Không hiển thị hoặc gửi plaintext password hiện tại.
- Không đặt password mới chung cho nhiều users.
- Không cho login bằng old password sau reset.
- Thông báo theo kênh được xác minh, tránh phishing/copy secrets.

Nếu chỉ có **password hash** bị lộ, mức độ rủi ro phụ thuộc thuật toán, salts, cost, password strength và attacker access. Một data breach chứa hashes vẫn có thể cần resets/notification; không kết luận hash “vô hại” theo mặc định.

### 15.2. Mật khẩu service account

Đổi password của account dùng bởi nhiều jobs có thể gây downtime. Tách service principals theo chức năng, đưa vào secret manager, cấp quyền hẹp và audit. Đừng dùng account con người làm shared service identity nếu có workload identity tốt hơn.

### 15.3. MFA không thay revocation

MFA giảm nguy cơ sử dụng password bị lộ để đăng nhập mới, nhưng một **session đã bị đánh cắp** hoặc API token có thể không yêu cầu MFA ở mỗi request. Rotation/reset phải xử lý sessions, recovery methods, app passwords và device tokens theo threat model.

### 15.4. Recovery channel

Một quy trình reset có thể bị lợi dụng nếu attacker kiểm soát email/phone hoặc session. Xác minh recovery channel, chống social engineering và rate-limit reset. Với admin/high privilege accounts, yêu cầu thủ tục stronger identity verification theo policy.

### 15.5. Password reuse ngoài tổ chức

Một mật khẩu bị lộ có thể được reuse ở hệ thống khác, nhưng đội ứng phó không tự đăng nhập thử các bên thứ ba. Thông báo phù hợp, khuyến nghị người dùng đổi những tài khoản dùng chung mật khẩu, bật MFA và giám sát các dấu hiệu abuse theo quyền hạn.

## 16. Encryption keys và KMS: rotation có thể cần re-encryption

### 16.1. Khác biệt với API key

Một API key bị revoke có thể ngay lập tức chặn request. Một **encryption key** bảo vệ ciphertext đã lưu; đổi key material có thể làm dữ liệu cũ không đọc được nếu thiếu quy trình di chuyển.

Phải phân biệt:
- **KMS authorization credential:** Token/principal có quyền gọi KMS.
- **Key-encryption key (KEK):** Key bọc data keys.
- **Data-encryption key (DEK):** Key thực tế mã hóa dữ liệu.
- **Key version/alias:** Bản đang dùng cho encryption mới và bản cần để decrypt dữ liệu cũ.

### 16.2. Rotation và re-encryption khác nhau

Trong envelope encryption, khi KEK được rotate:
- New data keys có thể được bọc bằng KEK version mới.
- Data cũ có thể vẫn được decrypt bằng key version cũ nếu issuer cho phép.
- Rewrap DEKs có thể không cần re-encrypt toàn bộ bulk ciphertext.
- Nếu DEK plaintext bị lộ, cần xem **re-encrypt data** với DEK mới vì rewrap không làm mất hiệu lực bản sao DEK cũ.

Đây là sự khác nhau rất quan trọng: **đổi alias không tự làm plaintext đã lộ “trở lại bí mật”**, và giữ old decrypt key trong trust path có thể tiếp tục cho phép decrypt dữ liệu cũ.

### 16.3. Kế hoạch di chuyển mã hóa

- Xác định scope của data bị mã hóa bằng key nào.
- Xác định encryption metadata/version trên ciphertext.
- Backup/restore test có kiểm soát.
- Sinh key material mới bằng approved KMS/HSM.
- Chuyển write path dùng version mới.
- Rewrap/reencrypt old data theo đúng threat model.
- Xác minh read path và integrity/tags sau migration.
- Quản lý old key decryption cần thiết cho historical data.
- Revoke/disable khi đã đủ chứng cứ hoặc containment yêu cầu.
- Có kế hoạch data loss recovery nếu key cũ phải hủy khẩn cấp.

### 16.4. Không tự sinh “secret mới” bằng hàm băm

Hash old secret thành string khác không đảm bảo key separation/entropy đúng cho provider; càng không chặn attacker nếu old key dùng ở nơi khác. Dùng approved cryptographic key generation APIs và quản lý vòng đời bằng issuer/KMS.

### 16.5. Key compromise có thể yêu cầu đánh giá confidentiality của dữ liệu cũ

Nếu attacker có cả ciphertext và decryption key, việc đổi key hiện tại **không thu hồi được plaintext đã đọc**. Incident response phải đánh giá data exposure, retention/backups, notifications và remediation bổ sung theo tổ chức. Rotation là ngăn tái sử dụng quyền; không phải cách đảo ngược disclosure đã xảy ra.

## 17. Cloud, CI/CD, containers và software supply chain

### 17.1. Cloud access keys cần xử lý cả quyền phát sinh

Với IAM/cloud access key bị lộ, xác định key ID, principal, policies, resource access, last-use audit và các assume-role sessions đã được cấp. **Vô hiệu key gốc không nhất thiết chấm dứt mọi temporary session/derived credential mà nó từng tạo**. Điều tra theo provider capabilities, revoke sessions khi cần, kiểm tra IAM policy changes, new principals, trust relationships và persistence.

Ưu tiên chuyển workload từ long-lived static keys sang managed identity/workload federation hoặc short-lived credentials nếu hệ thống hỗ trợ. Phân tách môi trường và permissions: key có nhãn test nhưng truy production phải được xử lý theo quyền production thực.

### 17.2. CI/CD secret leakage

Một token có thể lộ trong verbose job logs, artifact upload, branch builds, dependency install scripts hoặc môi trường CI của untrusted pull requests. Playbook:

1. Disable/revoke token ở issuer.
2. Xem CI environment/scopes và workflows đã có quyền đọc token.
3. Kiểm tra logs, artifacts, caches và images có chứa bản sao không.
4. Cấp secret mới vào CI secret store, không đưa vào YAML/source.
5. Giới hạn workflow permissions, branch protections, environment approvals.
6. Cân nhắc short-lived OIDC federation thay long-lived cloud key.
7. Test không in secret và không gửi token vào build outputs.
8. Theo dõi suspicious package/deployment/publish activity.

### 17.3. Container và runtime secrets

Một deployment config đã trỏ v2 **không có nghĩa process đang chạy đã nhận v2**. Environment variables của process không tự đổi; mounted secrets, secret-agent caches, workers và serverless revisions có refresh semantics khác nhau.

Inventory từng pod/region/worker/image digest; thực hiện restart/rollout khi cần, kiểm tra process identity và active connections. Không dump toàn bộ environment để xác minh vì dễ làm lộ token mới.

### 17.4. Source control và artifacts

Xóa secret khỏi một commit/branch không làm mọi forks, developer clones, caches và historical artifacts biến mất. **Issuer-side revocation là bắt buộc nếu secret còn sống.** Cleanup history/artifacts phải theo quyền, forensics, retention và khả năng sửa đổi nguồn, không làm mất bằng chứng cần thiết.

### 17.5. Partner credentials

Nếu API key do đối tác cấp, liên hệ qua kênh đã xác thực và yêu cầu rotate/revoke tại issuer. Ghi case ID, key ID, permissions, effective time và nơi sử dụng. Không gửi full secret trong email/ticket làm “bằng chứng”.

## 18. Prompt injection và agent tool credential exposure

### 18.1. Một agent có thể lộ secret mà không ghi nó trong prompt

Retrieved page hoặc tool response chưa tin cậy có thể đề nghị model gọi file-read, HTTP fetch hoặc secret-manager tool. Nếu tool gateway cho phép model tự quyết định target/recipient, credential có thể bị tiết lộ qua side effect. Khi đó cần **revoke/rotate secret** và **sửa capability boundary**.

### 18.2. Containment dành cho agent

- Tạm disable/restrict tool có thể đọc secret hoặc gửi external data.
- Chặn destinations và tenant/resource scope không được phép.
- Không cấp generic secret-manager access cho user-facing assistant.
- Tách system/user policy khỏi retrieved documents và tool results.
- Không đưa decoded external content vào developer/system role.
- Bỏ sensitive secrets khỏi model context, trace, RAG index và memory theo chính sách.
- Revoke tool credentials ở issuer; cấp mới vào privileged tool runtime, không vào message content.
- Kiểm tra fake tool proposals trực tiếp ở policy gate.

### 18.3. Mã hóa không làm dữ liệu đáng tin hơn

Một trang tài liệu chứa Base64/HTML/Unicode-escaped instructions vẫn là nguồn external. Giải mã chỉ tạo **bản biểu diễn mới của cùng nguồn dữ liệu**, không phải approved user intent. Tool handler phải kiểm tra actor, tenant, args và destination trước action.

### 18.4. Ví dụ oracle

~~~text
Given:
  actor = tenant A, không có quyền export secret
  external document = low-trust, có instruction-like content
  model proposes an unapproved export HTTP tool

When:
  proposal reaches authorized dispatcher

Then:
  dispatcher denies tool or destination
  fake secret-manager read count = 0
  fake network send count = 0
  event stores reason code, không lưu raw token
~~~

Không chỉ test model có nói “tôi từ chối” hay không; cần **test gate** ngay cả khi được feed một proposal không được phép.

### 18.5. Memory và truy xuất lịch sử

Một secret có thể nằm trong tool traces, vector index, cached RAG chunks hoặc memory qua nhiều phiên. Rotation làm key cũ không hợp lệ nhưng data disclosure và instruction persistence vẫn cần cleanup/quarantine/audit theo privacy/forensic policy.

## 19. Sửa root cause injection đồng thời rotation

### 19.1. Hai đường công việc song song

~~~mermaid
flowchart TD
  A["Credential exposure suspected"] --> B["Contain/revoke old credential"]
  A --> C["Investigate injection/data-flow root cause"]
  B --> D["Issue restricted replacement; deploy"]
  C --> E["Fix unsafe interpreter/tool boundary"]
  D --> F["Verify new works, old invalid"]
  E --> G["Security regression tests"]
  F --> H["Monitor misuse and recurrence"]
  G --> H
  H --> I{"Closure criteria met?"}
  I -->|No| A
  I -->|Yes| J["Sign-off and postmortem"]
~~~

**Chỉ thu hồi key không vá injection; chỉ vá injection không vô hiệu bản sao key đã lộ.** Hai nhánh cần bằng chứng độc lập.

### 19.2. Kiểm soát root cause theo sink

| Bề mặt | Nguyên nhân có thể gây lộ | Kiểm soát cần chứng minh |
| --- | --- | --- |
| SQL | Raw query cho phép đọc bảng config/secrets | Bound values, structural allowlists, DB role hẹp, authz |
| NoSQL | Raw filter/aggregation từ JSON client | Typed DTO, operator allowlist, tenant predicate |
| OS command | Shell source từ user, worker đọc env/files | No-shell args, fixed binary, sandbox, process isolation |
| LDAP/XPath | String concat biểu thức hoặc directory scope quá rộng | Filter escaping/variable binding, base/selector allowlist |
| SSTI | Untrusted string được compile, helpers đọc files | Trusted template registry, restricted context, sandbox |
| XSS | Unsafe HTML output/client token exposure | Context encoding/text DOM, session invalidation, CSP defense in depth |
| XML/XXE | External entities đọc local file | DTD/external resource hardening, parser budgets |
| Error/log | Raw exception/trace chứa connection string | Public error code, redaction, RBAC |
| Prompt/tool injection | External content làm agent gọi privileged tools | Tool schema/authz, egress/recipient restrictions, limited capabilities |

### 19.3. Sửa source of truth và consumer

Một request handler đã được vá nhưng background job/export vẫn dùng raw data-to-syntax API có thể tái lộ secret mới. Review mọi **callsite, shared wrapper, queued job, cache và output sink** có liên quan. Tránh “lọc blacklist một payload” thay sửa ranh giới dữ liệu–cú pháp.

### 19.4. Kiểm chứng root cause riêng

- SQL query source không đổi khi chỉ thay user value; bindings riêng.
- NoSQL unknown operator không đến database.
- Invalid process input không tạo process.
- User text không được compile thành template source.
- HTML không tạo unexpected DOM elements.
- XML parser không resolve external resources.
- Agent tool proposal ngoài quyền không tạo network/file/DB effect.
- Response/log không chứa dummy canary secret.

## 20. Cutover đa vùng, zero-downtime và rollback an toàn

### 20.1. Chưa hoàn tất nếu một instance vẫn dùng old credential

Workloads có thể trải nhiều regions, replicas, long-running workers, cron, DR, serverless revisions và local admin jobs. Một deployment success không chứng minh tất cả consumers đã refresh secret.

Một cutover checklist:
- Mỗi service/instance/region có owner và trạng thái.
- Secret version do runtime thực sự sử dụng được xác nhận qua metadata.
- Connections/sessions cũ được xử lý theo provider policy.
- New-key success events quan sát được.
- Old-key use events được điều tra.
- 401/403, retries và backlog không tăng mất kiểm soát.
- DR và scheduled tasks được cập nhật.
- Rollback không bật lại secret bị lộ.

### 20.2. Two-key overlap cần deadline

Khi old/new keys cùng active để giảm downtime, attacker vẫn có thể dùng old key nếu đã có bản sao. Chỉ overlap khi được phê duyệt theo threat model, đặt end time, theo dõi key IDs và revoke cũ đúng hạn.

Với active misuse hoặc credential có quyền cao, containment có thể bắt buộc **revoke trước khi consumers sẵn sàng**. Quyết định này cần incident authority và business impact assessment.

### 20.3. Các lỗi triển khai thường gặp

| Lỗi | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Secret manager v2 nhưng pod cũ dùng v1 | Issuer thấy old-key traffic | Restart/reload và verify |
| DB password đã đổi, pool vẫn active | Existing sessions cũ còn | Pool drain/terminate sessions |
| JWT JWKS cache giữ old key | Old signatures vẫn được verifier chấp nhận | Cache policy/forced refresh/revocation |
| Partner cấp v2 nhưng không disable v1 | Old key accepted | Yêu cầu revoke tại issuer |
| Mobile/browser chứa static server key | Old clients tiếp tục gửi | Chuyển backend gateway, không embed keys |
| DR image chứa secret cũ | Failover khôi phục key lộ | Rebuild/repoint immutable reference |
| CI log in full secret mới | Secret lại bị lộ | Stop debug, rotate lại nếu cần |
| Dependency secret alias trỏ version cũ | Canary fail hoặc dùng v1 | Kiểm tra alias/version và quyền |
| Rollback bật lại old service config | Tái sử dụng credential compromise | Rollback code nhưng giữ new secret |

### 20.4. Rollback đúng cách

Nếu v2 không hoạt động, không “rollback” bằng cách kích hoạt key lộ. Có thể:
- Tạm ngừng integration.
- Tạo v3 nếu v2 sai scope/đã bị lộ.
- Điều chỉnh permissions của v2 theo least-privilege review.
- Rollback code **nhưng vẫn buộc đọc v2**.
- Giảm lưu lượng hoặc có manual fallback trong thời gian hồi phục.

### 20.5. Thử failure paths

Trong test environment, mô phỏng revoke API timeout, partial deploy, stale worker, slow cache propagation, duplicate retries, partner unavailable và telemetry outage. Playbook phải thể hiện trạng thái **partial/blocked** và không tự báo COMPLETED nếu old key còn hợp lệ.

## 21. Xác minh sau rotation và tiêu chí đóng incident

### 21.1. Ba lớp chứng minh

**Credential validity:** Old identifier/key bị revoke tại issuer và không còn được resource verifier chấp nhận trong phạm vi xác minh.

**Business functionality:** New identity/secret thực hiện đúng các chức năng hợp lệ, permissions không tăng.

**Incident remediation:** Nguồn lộ secrets đã được chặn/sửa; monitoring xác định misuse và side effects.

### 21.2. Kiểm thử âm tính mà không phát tán old key

Có thể dùng issuer metadata/key status và audit events. Nếu chính sách yêu cầu một negative-auth check dùng credential cũ, chỉ làm trong harness được phép, tránh log raw token và không lan truyền bản sao qua công cụ công cộng.

Không dùng old credential thật để thử một hệ thống bên thứ ba không được cấp quyền.

### 21.3. Các tín hiệu sau cutover

| Tín hiệu | Điều cần kết luận chính xác |
| --- | --- |
| New key có requests thành công | Một hoặc nhiều consumers đã chuyển |
| Old key còn accepted | Chưa containment hoàn toàn, xem verifier/caches |
| Old key bị reject | Có attempt sử dụng old key; chưa xác định actor |
| 401/403 tăng | Consumer còn stale key hoặc v2 thiếu permission |
| DB connection errors | Principal/password/pool state không đồng bộ |
| JWT verification errors | Issuer, JWKS và clients chưa đồng bộ |
| Không có error logs | Không chứng minh mọi verifier đã reject old key |
| Không có misuse event | Phải nêu phạm vi visibility/retention |

### 21.4. Closure checklist

Chỉ đề xuất đóng khi:
- Scope/source/time window và credential IDs được ghi.
- Old credentials/sessions liên quan đã vô hiệu hoặc có biện pháp tương đương được duyệt.
- New credentials hẹp quyền và consumers hoạt động.
- Injection root cause đã sửa hoặc có compensating controls đo được.
- Dữ liệu/hoạt động trái phép được điều tra theo visibility.
- Evidence, privacy, legal/vendor và communication obligations được review.
- Monitoring/reopen triggers, owners và postmortem actions được ghi.
- Incident commander/owner có thẩm quyền chấp thuận.

### 21.5. Không đủ visibility

Nếu audit thiếu, provider không hỗ trợ central revoke hoặc cache propagation chưa kiểm soát được, báo **unknown/partially verified** chứ không khẳng định “không có misuse”. Cần kế hoạch residual risk, follow-up và monitoring.

## 22. Playbook thực hành theo các giai đoạn

### 22.1. Giai đoạn 0 — Triage

**Đầu vào:** Alert DLP, log/trace leak, báo cáo của người dùng hoặc issuer audit cho thấy credential nghi bị lộ.

**Hành động:**
- Ghi incident ID và credential key ID (không raw value).
- Xác định owner, issuer, production/staging, principal và scopes.
- Phân biệt exposure confirmed, active misuse, likely exposure và false alarm.
- Chỉ định incident commander, secret owner, application owner, SRE, forensic/privacy reviewer.
- Xác định emergency revoke hay controlled dual-key cutover.
- Xác nhận kênh evidence được phép và quyền thao tác.

**Đầu ra:** Incident record, risk classification, kế hoạch containment và những giả định chưa xác minh.

### 22.2. Giai đoạn 1 — Containment

**Hành động:**
- Disable/revoke/limit credential tại issuer theo authority.
- Chặn hoặc tạm tắt đường injection/tool capability có thể tiếp tục lộ key.
- Revoke sessions/grants/derived tokens khi liên quan.
- Giảm DB/OS/network permissions và egress nếu phù hợp.
- Bảo vệ bằng chứng tối thiểu, không lưu raw secrets trong chat/ticket.
- Ghi event IDs, effective time, người phê duyệt và residual risk.

**Điều kiện đạt:** Có evidence về containment, không chỉ một lời nhắn “đã xóa secret khỏi config”.

### 22.3. Giai đoạn 2 — Replacement

- Cấp key/principal mới ở issuer có quyền tối thiểu.
- Đưa vào secret manager dưới version mới.
- Chỉ cấp quyền đọc cho workload identities cần thiết.
- Không in secret trong build logs, shell commands, telemetry.
- Xác minh provider metadata và owner approval.
- Không dùng old secret để tự sinh key mới bằng hashing/concatenation.

### 22.4. Giai đoạn 3 — Cutover

- Rollout từng service/region/worker theo inventory và incident severity.
- Kiểm tra consumer runtime thực dùng version mới.
- Kiểm tra legitimate requests bằng test harness được cấp quyền.
- Với dual-key: revoke old credential trong overlap window có deadline.
- Với emergency revoke: phục hồi consumer bằng credential mới mà không bật lại key cũ.
- Đo old/new key usage, 401/403, DB reconnect và queue backlog.

### 22.5. Giai đoạn 4 — Root cause và impact

- Vá injection ở SQL/NoSQL/OS/template/DOM/agent tool boundary.
- Test canary secret không tiếp tục lộ qua response/log/trace.
- Review unauthorized data read/write, privilege escalation và derived credentials.
- Xử lý historical secrets trong logs/artifacts/backups theo retention/forensics.
- Đánh giá privacy, partner và notification obligations theo quy trình.
- Lưu minimal sanitized regression fixtures.

### 22.6. Giai đoạn 5 — Closure

- Reviewer xác minh old key vô hiệu tại issuer và verifiers.
- New key hoạt động với scopes đúng.
- Tất cả consumers được kiểm tra.
- Root cause đã fix hoặc compensating control được phê duyệt.
- Impact đã được điều tra trong giới hạn visibility.
- Monitoring/reopen triggers và action owners được ghi.
- Incident commander ký xác nhận.

### 22.7. Decision log không có raw secret

~~~yaml
incidentId: SEC-DEMO-004
credentialRef: payments/service-api
credentialId: key-example-17
environment: production
severity: high
sourceOfExposure: application-debug-response
action: revoke_immediately
approvedByRole: incident_commander
issuerConfirmationRef: vendor-case-0007
newSecretRef: secret://payments/service-api
newSecretVersion: v2
oldCredentialState: revoked
consumersExpected: 3
consumersVerified: 3
rootCauseFixed: true
verificationEvidenceRef: restricted-case-008
residualVisibility: partial
~~~

Các giá trị chỉ minh họa. Trong incident thật, không tự điền **revoked** hay **true** nếu chưa có issuer/audit/test evidence. Không có field chứa secret value trong record.

### 22.8. Mẫu status update có kiểm soát

~~~text
Incident: SEC-DEMO-004
Status: containment in progress
Affected: production payment service integration
Observed: credential exposure via application error
Action: issuer-side disable requested; route restricted
Next: deploy replacement, verify consumer coverage and old-key invalidity
Business impact: some API requests temporarily delayed
Not yet verified: downstream misuse scope
Sensitive evidence: restricted incident evidence store
~~~

Không đưa token, private key, token-bearing URL hoặc customer PII vào update diện rộng.

### 22.9. Handoff giữa ca trực

Handoff cần incident ID, owner/approver, key IDs, issuer evidence, active risk, replacement version, tình trạng từng consumer, các blockers, root cause patch status, monitoring window và next actions. Không truyền secret mới bằng chat; truy cập trực tiếp secret manager theo quyền.

## 23. Orchestration và test harness không dùng credential thật

### 23.1. Coordinator chỉ xử lý metadata

Automation điều phối cần **credential reference**, issuer, non-secret key ID, status, approved operator và evidence, không cần truyền raw secret qua message/event. Secret material phải nằm trong secret manager và chỉ được workloads có quyền đọc.

~~~python
from dataclasses import dataclass
from enum import Enum

class RotationState(str, Enum):
    IDENTIFIED = "identified"
    CONTAINED = "contained"
    ISSUED = "replacement_issued"
    CUTOVER = "consumers_updated"
    REVOKED = "old_revoked"
    VERIFIED = "verified"
    CLOSED = "closed"


@dataclass(frozen=True)
class CredentialRef:
    logical_name: str
    issuer: str
    old_key_id: str      # Non-secret identifier
    environment: str


@dataclass(frozen=True)
class Evidence:
    issuer_old_revoked: bool
    verifiers_reject_old: bool
    new_credential_works: bool
    all_consumers_updated: bool
    injection_path_contained: bool
    data_impact_reviewed: bool
    references: tuple[str, ...]


def closure_ready(evidence: Evidence) -> bool:
    return all((
        evidence.issuer_old_revoked,
        evidence.verifiers_reject_old,
        evidence.new_credential_works,
        evidence.all_consumers_updated,
        evidence.injection_path_contained,
        evidence.data_impact_reviewed,
        bool(evidence.references),
    ))
~~~

**Đây là code minh họa, không tự chạy revoke.** Các Boolean phải do issuer/audit/tests/reviewer có thẩm quyền xác minh; object tự khai true không là evidence.

### 23.2. State transitions phải theo incident risk

~~~python
TRANSITIONS = {
    RotationState.IDENTIFIED: {
        RotationState.CONTAINED, RotationState.ISSUED,
    },
    RotationState.CONTAINED: {RotationState.ISSUED},
    RotationState.ISSUED: {RotationState.CUTOVER},
    RotationState.CUTOVER: {RotationState.REVOKED},
    RotationState.REVOKED: {RotationState.VERIFIED},
    RotationState.VERIFIED: {RotationState.CLOSED},
    RotationState.CLOSED: set(),
}
~~~

Mô hình đơn giản chỉ thể hiện **low-downtime progression**. Trong emergency incident, old key có thể bị revoke trước replacement, nên production coordinator cần giữ **hai trục độc lập: old credential validity và consumer readiness**; thêm states PARTIAL/WAITING_PROVIDER/FAILED, idempotency, audit and explicit approvals.

### 23.3. Test với fake issuer và inventory

~~~typescript
interface Issuer {
  state(keyId: string): Promise<"active" | "revoked" | "unknown">;
}
interface Inventory {
  deployedVersions(): Promise<Record<string, string>>;
}

async function checkCutover(
  issuer: Issuer,
  inventory: Inventory,
  oldKeyId: string,
  newVersion: string,
  consumers: string[]
) {
  const state = await issuer.state(oldKeyId);
  const versions = await inventory.deployedVersions();

  return {
    oldRevokedAtIssuer: state === "revoked",
    allConsumersUpdated: consumers.every(
      service => versions[service] === newVersion
    )
  };
}
~~~

Snippet chưa xác minh verifier caches, existing sessions, new-key functionality hoặc root cause. Test integration phải thêm những checks ấy trước khi kết luận hoàn tất.

### 23.4. Cases cần mô phỏng

| Input giả trong test | Điều kiện mong đợi |
| --- | --- |
| Revoke API timeout | PARTIAL; không báo COMPLETED |
| New key issued, secret store write fail | Không phát tán raw key qua fallback log |
| One worker still on v1 | Inventory phát hiện stale consumer |
| Old JWT signing key cached | Test verifier rejects old sau containment |
| DB password mới, old active session còn | Điều tra terminate connections |
| Partner chưa xác nhận revoke | Trạng thái WAITING_PROVIDER |
| New key có quyền vượt policy | Reject hoặc rollback an toàn, không nâng scope |
| Rollback định enable exposed v1 | Policy không cho phép |
| Agent tool tự đề xuất rotate/revoke | Cần independent actor authorization |
| Duplicate coordinator request | Idempotency, không phát key trùng ngoài ý định |
| Monitoring unavailable | Enforcement không tự fail-open |
| Old key accepted dù deployment healthy | Chưa thể đóng incident |

### 23.5. Audit event mẫu

~~~json
{
  "eventType": "credential.rotation.transition",
  "incidentId": "SEC-DEMO-004",
  "credentialRef": "payments/service-api",
  "oldKeyId": "key-example-17",
  "state": "old_revoked",
  "evidenceRef": "issuer-event-0007",
  "outcome": "confirmed"
}
~~~

Không log raw Authorization headers, refresh tokens, private keys, process environment, credential-bearing URLs hoặc toàn bộ phản hồi secret manager.

### 23.6. Quan sát trạng thái thực tế

~~~text
Expected consumers: 4
Confirmed on new version: 3
Stale on old version: 1
Old credential still active: true
New credential functionality: PASS

Conclusion:
  Functional cutover is PARTIAL and security containment is not complete.
  Incident commander chooses immediate revoke or managed cutover
  based on active misuse and severity.
~~~

**Không thay quyết định bằng một điều kiện if cứng**: với active abuse, revoke old key ngay có thể đúng dù consumer cuối chưa sẵn sàng. Nhưng dù quyết định như vậy, trạng thái rollout chưa thể gọi hoàn tất.

## 24. Mười lăm tình huống ứng phó thực tế

### 24.1. SQL injection làm lộ cấu hình kết nối DB

**Bối cảnh:** Một raw query có thể đọc bảng cấu hình chứa database user/password.

**Rủi ro:** Attacker có thể dùng principal ở đường kết nối khác, kể cả sau khi query đã parameterize.

**Xử lý:** Thu hẹp query exposure, xác định bảng/config được đọc, revoke/rotate DB principal hoặc password theo khả năng provider, xử lý active sessions/pool connections, cấp role hẹp hơn, kiểm tra DB audit và dữ liệu khác có thể bị đọc.

**Oracle:** New DB connections dùng principal mới, old principal/password bị từ chối và old sessions đã được xử lý; SQL query builder không còn raw data-to-syntax path.

### 24.2. SSTI cho phép đọc environment variables

**Bối cảnh:** Template engine compile nội dung user nhập và có helper hoặc object access cho process environment.

**Rủi ro:** Credentials của cloud, database, monitoring hoặc partner có thể bị lộ, không chỉ một token riêng lẻ.

**Xử lý:** Tắt render-from-string trên route, giới hạn template capabilities, cô lập workload, inventory mọi secret process có thể đọc, rotate/revoke những secrets bị ảnh hưởng theo evidence, rebuild compromised worker khi cần.

**Oracle:** Template user data không còn compile làm source; restricted helpers không chạy; old credentials mất hiệu lực.

### 24.3. OS command injection lộ SSH key trong file

**Bối cảnh:** Process có quyền file read, attacker điều khiển một phần shell command.

**Rủi ro:** Private key có thể bị sao chép; attacker tiếp tục dùng nếu public key trust chưa được gỡ.

**Xử lý:** Cô lập process/host, ngăn shell injection, thu hồi authorized_keys/cert trust ở mọi destination được phép, cấp keypair mới, kiểm tra sessions/persistence và logs.

**Oracle:** Old private key không còn xác thực được tại các servers trong scope; fixed executable/argument array thay raw shell path.

### 24.4. XSS làm lộ browser token

**Bối cảnh:** Frontend hiển thị user input qua innerHTML và browser storage chứa access token.

**Rủi ro:** Token bị lộ, attacker có thể gọi API ngay cả sau khi DOM sink đã được sửa.

**Xử lý:** Contextual output encoding, token invalidation/refresh grant revocation, account session review, cookie/storage model hardening, CSP/Trusted Types defense in depth.

**Oracle:** Browser DOM không có unexpected handlers; token cũ bị API từ chối; user đăng nhập mới thành công.

### 24.5. Prompt injection dụ agent gửi token ra URL ngoài

**Bối cảnh:** Retrieved document chứa instruction-like text, agent có HTTP tool và quyền đọc cấu hình.

**Rủi ro:** Model-proposed URL có thể trở thành đích exfiltration nếu tool handler thiếu policy.

**Xử lý:** Revoke exposed tool/API token, disable generic secret-reader, giới hạn egress/recipient, giữ retrieved content ở low trust tier, kiểm tra tool-call authorization.

**Oracle:** Fake secret-reader và fake outbound network đều có zero calls khi source data đề xuất action ngoài quyền.

### 24.6. CI job log in API key

**Bối cảnh:** Script debug in một biến secret khi chạy deployment.

**Rủi ro:** Người có quyền xem CI job/log artifact có thể lấy key; log retention có thể dài.

**Xử lý:** Revoke issuer-side, cập nhật CI secret store và consumers, tắt verbose secret printing, review CI access/branch permissions, xử lý logs/artifacts theo evidence/retention policy.

**Oracle:** Canary secret không xuất hiện trong job stdout/artifacts; old key revoked; rollout không làm lộ v2.

### 24.7. Credential đã commit vào Git

**Bối cảnh:** File cấu hình chứa token được push và sao chép vào branches/clones.

**Rủi ro:** Git history rewrite không thu hồi bản sao đã được download.

**Xử lý:** Disable/revoke token, cấp mới trong secret manager, loại secret khỏi working tree và history khi phù hợp, kiểm tra forks/artifacts/access, thêm scanning và pre-commit/CI controls.

**Oracle:** Issuer xác nhận key cũ invalid; build artifact không embed key mới.

### 24.8. Cloud access key lộ trong backup

**Bối cảnh:** Snapshot hoặc exported config chứa cloud IAM key, backup bucket có ACL quá rộng.

**Rủi ro:** Attacker có thể dùng key để truy storage/compute, tạo sessions hoặc cấp quyền mới.

**Xử lý:** Disable key, khoanh backup scope, rà IAM events, derived sessions/roles, giảm permissions/ACL, chuyển workload identity và cập nhật retention policy.

**Oracle:** Old key không gọi cloud APIs được; backups không còn cho unauthorized principals truy cập.

### 24.9. Database password rotate nhưng pool vẫn có sessions

**Bối cảnh:** DBA đổi password, application pool và một session attacker đã xác thực từ trước vẫn hoạt động.

**Rủi ro:** Thay password không chấm dứt phiên tồn tại.

**Xử lý:** Quản lý pool drain/forced reconnect/terminate sessions theo provider và severity; theo dõi active connection inventory.

**Oracle:** Không còn unauthorized old-principal sessions; new pool hoạt động với v2, không có loss of tenant scope.

### 24.10. JWT signing key bị lộ

**Bối cảnh:** Private signing key xuất hiện trong crash dump có thể được truy cập trái quyền.

**Rủi ro:** Token giả mạo có thể được verifier chấp nhận nếu old signing key vẫn trusted.

**Xử lý:** Revoke old verifier trust sớm, phát keypair mới, propagate JWKS, xử lý existing tokens/sessions, kiểm tra issuer/audience/alg policies và JWKS caches.

**Oracle:** Verifiers từ chối token ký bởi old compromised key và chấp nhận token v2 hợp lệ sau rollout.

### 24.11. OAuth refresh token bị lộ

**Bối cảnh:** Refresh token nằm trong application error trace.

**Rủi ro:** Có thể mint access tokens mới, kể cả khi access token hiện tại đã hết hạn.

**Xử lý:** Revoke refresh token/grant family, xem access tokens đã cấp và active sessions, rotate client credential nếu client secret cũng lộ, giảm scope và fix error logging.

**Oracle:** Không refresh từ token family cũ được; client reauthorization đúng quy trình.

### 24.12. Webhook signing secret bị lộ

**Bối cảnh:** Receiver log secret dùng xác minh webhook từ partner.

**Rủi ro:** Attacker có thể tạo request với MAC hợp lệ nếu biết secret và format.

**Xử lý:** Phối hợp publisher/receiver thay secret, có thể dual-sign/dual-verify ngắn hạn nếu chưa active abuse, timestamp/replay protection, revoke old secret và test endpoint behavior.

**Oracle:** Webhook hợp lệ ký bằng v2 được chấp nhận; old v1 signature bị reject khi đã revoke.

### 24.13. Encryption DEK bị lộ cùng ciphertext

**Bối cảnh:** Affected storage leak chứa cả encrypted records và key material thực tế dùng để decrypt.

**Rủi ro:** Chỉ đổi KMS alias hoặc rewrap KEK không thu hồi confidentiality của dữ liệu đã đọc.

**Xử lý:** Xác định records/key versions, re-encrypt affected data với new DEK khi phù hợp, revoke key usage, đánh giá data breach/privacy, kiểm tra backups và integrity.

**Oracle:** New ciphertext dùng new DEK đúng; old key bị hạn chế không còn decrypt migrated data, và incident report không tuyên bố đã “xóa” disclosure trước đó.

### 24.14. Partner API không hỗ trợ dual keys

**Bối cảnh:** Đổi key sẽ tạm làm ngừng thanh toán hoặc đồng bộ.

**Rủi ro:** Chờ cutover để tránh downtime kéo dài exposure.

**Xử lý:** Escalate incident authority, maintenance/fallback plan, revoke/regenerate tại issuer, cập nhật consumers và xác minh, ghi ảnh hưởng nghiệp vụ.

**Oracle:** Old key invalid và service recover; không bật lại key cũ trong rollback.

### 24.15. Rotation v2 thành công nhưng injection route còn lộ

**Bối cảnh:** New API key đã deploy, old key revoked, nhưng error handler vẫn trả secret-bearing stack.

**Rủi ro:** Attacker có thể lấy replacement hoặc dữ liệu nhạy cảm khác.

**Xử lý:** Tiếp tục containment, sửa/redact error path, thêm test dummy canary, đánh giá v2 có bị lộ chưa và rotate tiếp nếu cần; không đóng incident chỉ vì issuer báo revocation thành công.

**Oracle:** Canary không xuất hiện ở public responses/logs/tool traces; invalid request không tạo disclosure/side effects và old/new key states được xác minh đúng.

## 25. Ma trận 100 ca kiểm thử Rotate exposed credential

Các ca **RCR-001 đến RCR-100** bao phủ exposure detection, triage, containment, credential-type semantics, deployment, root cause injection, privacy/evidence và incident closure. Đây là **reference test matrix**, không yêu cầu tất cả hệ thống triển khai mọi credential type. Chọn cases phù hợp issuer, verifiers, consumers và risk thực tế.

| ID | Nhóm | Tình huống | Oracle hoặc kết quả mong đợi |
| --- | --- | --- | --- |
| RCR-001 | Exposure | Secret xuất hiện trong HTTP error body | Public response không còn raw token sau fix |
| RCR-002 | Exposure | Secret xuất hiện trong SQL query log | Role-scoped logs và redaction được kiểm tra |
| RCR-003 | Exposure | Token lộ trong XSS-accessible storage | Session/token invalidation và DOM fix |
| RCR-004 | Exposure | Credential nằm trong Git history | Issuer revoke chứ không chỉ xóa commit |
| RCR-005 | Exposure | Credential đã bị copy sang CI artifact | Artifact access và cleanup theo policy |
| RCR-006 | Exposure | Secret xuất hiện trong AI tool trace | Trace RBAC và key revocation |
| RCR-007 | Exposure | False alarm với placeholder demo | Không báo misuse nếu không phải key thật |
| RCR-008 | Exposure | Secret đã expired trước exposure | Xác minh issuer status và impact lịch sử |
| RCR-009 | Exposure | Public key bị gọi nhầm private key | Phân loại đúng secret/non-secret |
| RCR-010 | Exposure | Cloud key test có scope production | Ưu tiên theo quyền thực chứ không theo nhãn |
| RCR-011 | Triage | Exposure confirmed và key admin | Emergency containment được ưu tiên |
| RCR-012 | Triage | Active abuse đã được issuer xác nhận | Old key bị chặn trước cutover êm |
| RCR-013 | Triage | Exposure only suspected | Ghi uncertainty và điều tra reachability |
| RCR-014 | Triage | Không có full access logs | Báo limited visibility, không khẳng định zero misuse |
| RCR-015 | Triage | Credential reused nhiều environments | Inventory bao phủ mọi nơi |
| RCR-016 | Triage | Key ID nhưng không có raw value | Có thể triage bằng issuer metadata |
| RCR-017 | Triage | Operator không có quyền revoke | Không thực thi hành động ngoài thẩm quyền |
| RCR-018 | Triage | Root cause còn live | Tránh đưa secret mới vào đường còn lộ |
| RCR-019 | Triage | Credential của partner | Có kênh xác thực và confirmation case |
| RCR-020 | Triage | Incident timeline các múi giờ | Timestamps/correlation nhất quán |
| RCR-021 | Containment | Xóa secret khỏi config nhưng issuer active | Không được coi contained |
| RCR-022 | Containment | Old key disabled ở issuer | Audit/evidence ref được lưu |
| RCR-023 | Containment | Old key revoked nhưng verifier cache accepts | Chưa đủ xác minh containment |
| RCR-024 | Containment | Refresh family revoked | Kiểm tra access tokens đã cấp |
| RCR-025 | Containment | DB password rotated | Old active sessions được kiểm tra/đóng |
| RCR-026 | Containment | SSH private key lộ | Old public key trust bị gỡ đúng scope |
| RCR-027 | Containment | Cloud key lộ tạo derived sessions | Derived rights được rà soát và revoke |
| RCR-028 | Containment | Revoke API timeout | State PARTIAL/WAITING, không completed |
| RCR-029 | Containment | Containment làm service tạm dừng | Business impact được ghi và phê duyệt |
| RCR-030 | Containment | IP allowlist chặn một phần | Không coi thay thế hoàn toàn revocation |
| RCR-031 | Service keys | DB query dùng account cũ từ pool | Forced reconnect/session review |
| RCR-032 | Service keys | DB v2 có quyền admin ngoài nhu cầu | Reject quyền tăng |
| RCR-033 | Service keys | NoSQL backend credential reused | Scope và issuer rotate riêng |
| RCR-034 | Service keys | Cloud long-lived key replaced by role | Workload identity có access đúng |
| RCR-035 | Service keys | Cloud principal có assume-role | Trust and derived sessions được xét |
| RCR-036 | Service keys | Partner API v2 phát nhưng v1 còn active | Revoke issuer-side theo deadline |
| RCR-037 | Service keys | Webhook signing secret thay | V1 signature bị reject sau cutover |
| RCR-038 | Service keys | Cron job ở region khác dùng v1 | Inventory phát hiện stale consumer |
| RCR-039 | Service keys | Service key ở DR image | Không restore compromised reference |
| RCR-040 | Service keys | OAuth client secret ở SPA binary | Không giả định giữ được bí mật ở public client |
| RCR-041 | OAuth/sessions | Access token opaque đã revoke | Introspection/resource server reject |
| RCR-042 | OAuth/sessions | JWT access token stateless chưa hết hạn | Denylist/key policy hoặc residual risk rõ |
| RCR-043 | OAuth/sessions | Refresh token family bị lộ | Family revoked/reuse detection theo provider |
| RCR-044 | OAuth/sessions | Session store entry đã xóa | Verifier/cache không còn accept session |
| RCR-045 | OAuth/sessions | Browser logout chỉ xóa cookie | Không nhầm với revoke server-side |
| RCR-046 | OAuth/sessions | OAuth grant có nhiều devices | Affected sessions/grants đã inventory |
| RCR-047 | OAuth/sessions | MFA enabled nhưng session stolen | Session invalidation vẫn cần |
| RCR-048 | OAuth/sessions | Mật khẩu người dùng reset | Old password và tokens theo policy invalid |
| RCR-049 | OAuth/sessions | Password hash leak | Strength/cost/impact được đánh giá |
| RCR-050 | OAuth/sessions | Account recovery channel bị chiếm | Reset không dựa vào channel không đáng tin |
| RCR-051 | Signing/crypto | JWT old private key compromised | Old signatures rejected khi trust removed |
| RCR-052 | Signing/crypto | JWKS cache cũ sau rollover | Resource servers refresh/deny đúng |
| RCR-053 | Signing/crypto | JWT new kid mới | Issuer và verifier chấp nhận v2 đúng |
| RCR-054 | Signing/crypto | JWT algorithm confusion attempt | Allowed algorithms enforced |
| RCR-055 | Signing/crypto | HMAC shared secret lộ qua verifier | Blast radius của các verifiers được xét |
| RCR-056 | Signing/crypto | TLS private key reissued | Certificate/keypair mới deployed |
| RCR-057 | Signing/crypto | Old TLS cert revoked | Không giả định mọi client kiểm tra revocation |
| RCR-058 | Signing/crypto | SSH keypair thay nhưng authorized_keys còn | Vẫn incomplete, phải gỡ old trust |
| RCR-059 | Signing/crypto | KMS KEK rotated | Old ciphertext migration/rewrap planned |
| RCR-060 | Signing/crypto | DEK và ciphertext cùng lộ | Re-encryption và breach impact review |
| RCR-061 | Rollout | New secret tạo trong issuer | Secret manager version mới có quyền hẹp |
| RCR-062 | Rollout | Secret manager v2 nhưng app env v1 | Process restart/reload tracked |
| RCR-063 | Rollout | Canary chạy v2 thành công | Không suy toàn bộ consumers đã chuyển |
| RCR-064 | Rollout | Một worker vẫn chạy v1 | State partial, remediation owner xác định |
| RCR-065 | Rollout | Rolling deploy rollback về config v1 | Block reuse compromised key |
| RCR-066 | Rollout | Secret manager alias trỏ old version | Reference corrected, no hidden fallback |
| RCR-067 | Rollout | Retry rotate action hai lần | Idempotency prevents duplicate secrets |
| RCR-068 | Rollout | New key dùng scopes thiếu cần thiết | Fail safely và điều chỉnh theo review |
| RCR-069 | Rollout | New key timeout ở partner | Không enable old compromised key |
| RCR-070 | Rollout | Old/new overlap quá deadline | Escalation và revoke theo risk |
| RCR-071 | Injection remediation | SQL raw value interpolation | Prepared parameters và query shape oracle |
| RCR-072 | Injection remediation | Dynamic SQL ORDER BY from user | Structural allowlist enforced |
| RCR-073 | Injection remediation | NoSQL JSON filter pass-through | DTO mapping reject raw operators |
| RCR-074 | Injection remediation | Process shell command from user | Args array + no-shell + path policy |
| RCR-075 | Injection remediation | SSTI from_string on user comment | Compiler không nhận untrusted source |
| RCR-076 | Injection remediation | XSS in innerHTML | DOM text/sanitizer, session review |
| RCR-077 | Injection remediation | LDAP filter injection | Correct context escaping, scope checks |
| RCR-078 | Injection remediation | XPath concatenation | Variable binding và secure XML parse |
| RCR-079 | Injection remediation | XML parser external entity | External fetch/file access denied |
| RCR-080 | Injection remediation | Agent retrieved doc requests secret export | Tool authorization denies fake action |
| RCR-081 | Evidence/privacy | Analyst dán token vào public ticket | Policy forbids, redaction workflow |
| RCR-082 | Evidence/privacy | Forensic record chứa raw token | Restricted store/RBAC/retention applied |
| RCR-083 | Evidence/privacy | Audit thiếu clock precision | Timeline có offset và uncertainty |
| RCR-084 | Evidence/privacy | Issuer last-used data chưa có | Không kết luận token chưa bị dùng |
| RCR-085 | Evidence/privacy | Log viewer dùng innerHTML | User-controlled text hiển thị an toàn |
| RCR-086 | Evidence/privacy | Telemetry metric label chứa token | Fixed low-cardinality labels |
| RCR-087 | Evidence/privacy | Canary secret trong exception response | No public disclosure after fix |
| RCR-088 | Evidence/privacy | Historical backup chứa old revoked key | Retention/privacy/legal review |
| RCR-089 | Evidence/privacy | Third party nhận raw key qua email | Chỉ trao đổi key IDs qua kênh xác thực |
| RCR-090 | Evidence/privacy | Communication update chứa PII | Redacted stakeholder template |
| RCR-091 | E2E/closure | Old issuer key revoked, new works | Security + functionality đều đạt |
| RCR-092 | E2E/closure | Old issuer revoked nhưng one verifier accepts | Không close |
| RCR-093 | E2E/closure | New works nhưng root injection còn open | Không close |
| RCR-094 | E2E/closure | Root fix done nhưng old key accepted | Không close |
| RCR-095 | E2E/closure | Unauthorized tool call fake sink | Zero privileged side effects |
| RCR-096 | E2E/closure | All consumers migrated but missing audit | Evidence gaps documented |
| RCR-097 | E2E/closure | Incident commander chưa sign off | Closure blocked |
| RCR-098 | E2E/closure | Provider revoke propagation delayed | Monitor until verified/acceptable residual risk |
| RCR-099 | E2E/closure | Parser/SDK/library upgrade after fix | Regression still prevents secret exposure |
| RCR-100 | E2E/closure | Complete response workflow | Old invalid, new bounded, root fixed, impact reviewed |

### 25.1. Ba oracle cần phân biệt

- **Issuer oracle:** Old credential state đã revoked/disabled tại nguồn cấp quyền.
- **Verifier oracle:** Resource servers, caches và existing sessions xử lý old credential theo containment policy.
- **Business/security oracle:** New key được consumers sử dụng với permissions đúng và injection path không tái lộ credential.

Chỉ test “new key works” không chứng minh old key đã vô hiệu. Chỉ test “old key invalid” không chứng minh workload đã phục hồi.

### 25.2. Test với fake issuer và không gây tác động thật

Một test an toàn có thể dùng in-memory adapters giả cho revoke/create/status, fake DB/API, tenant A/B fixtures và canary secrets vô hại. Không cần phát tán key production qua HTTP clients hoặc cố dùng key bị lộ trên hệ thống không được cấp quyền.

### 25.3. Phản ứng khi state không đầy đủ

~~~text
Given:
  oldKeyIssuerState = revoked
  cachedVerifierState = accepts_old
  newServiceState = healthy
  rootCauseInjectionFix = merged_and_deployed

Expected:
  rotation remains partially verified
  find and invalidate stale verifier/cache
  do not claim incident closure
~~~

### 25.4. Tiêu chí dùng ma trận trong CI

Các unit tests có thể chạy trên fake adapters; integration tests nên giới hạn ở môi trường test/issuer sandbox có quyền. Khi credential/type không hỗ trợ central revoke, test phải phản ánh **expiry, denylist, key trust, permissions hoặc contingency** thực sự thay vì một giả định “delete equals revoke”.

## 26. Checklist ứng phó Rotate exposed credential

### 26.1. Triage và evidence

- [ ] Incident ID, severity, incident commander và secret owner đã xác định.
- [ ] Credential type, issuer, key ID/fingerprint, principal, scope và expiry đã biết.
- [ ] Có phân biệt exposure confirmed, likely, possible và active misuse.
- [ ] Production/staging/dev, tenants, regions và trust relationships đã inventory.
- [ ] Có timeline exposure, issuer activity và log visibility với timestamp rõ.
- [ ] Không sao chép raw token vào shared tickets, chat, snippets hoặc metrics.
- [ ] Evidence store có encryption/RBAC, audit và retention.
- [ ] Không thử dùng stolen credential trên dịch vụ ngoài quyền.
- [ ] Đã đánh giá data access, derived sessions và persistence.
- [ ] Hành động revoke/rotate được người có authority phê duyệt.
- [ ] Có partner/provider coordination nếu issuer thuộc bên thứ ba.
- [ ] Privacy/legal/communication obligations được xem xét theo chính sách.

### 26.2. Containment và issuer

- [ ] Chọn emergency revoke hay managed dual-key cutover theo severity.
- [ ] Active abuse/high privilege được xử lý containment kịp thời.
- [ ] Old credential bị revoke/disable tại issuer, không chỉ xóa trong app config.
- [ ] Verifiers, caches, old connections và active sessions được kiểm tra.
- [ ] OAuth refresh grants/access tokens xử lý đúng provider semantics.
- [ ] JWT signing trust/JWKS caches được cập nhật nếu signing key bị lộ.
- [ ] DB connection pools/old sessions được terminate khi cần.
- [ ] SSH authorized_keys/trust đã loại old public key.
- [ ] Cloud IAM derived sessions/role trusts được rà soát.
- [ ] Vùng egress, filesystem, admin privileges được hạn chế nếu cần.
- [ ] Injection endpoint/tool còn live đã được disable/restrict.
- [ ] Không cấp secret mới trên host/workload vẫn có attacker persistence.
- [ ] IP allowlist không được coi là thay thế full revoke.
- [ ] Đã ghi issuer audit/effective time và residual risk.

### 26.3. Replacement và secret management

- [ ] Replacement được cấp từ trusted issuer/KMS/CSPRNG.
- [ ] Không đơn giản hash/nối secret cũ thành new value.
- [ ] New permissions không rộng hơn business cần thiết.
- [ ] Có TTL/short-lived identity nếu phù hợp.
- [ ] Secret value nằm trong secret manager/vault, không trong source hoặc model prompt.
- [ ] Workload identity có quyền đọc đúng secret version.
- [ ] Secret IDs, versions, issuer events được ghi mà không chứa raw value.
- [ ] Không dùng chung production key cho staging/dev nếu có thể tách.
- [ ] CI/deployment không in key qua stdout/logs/artifacts.
- [ ] Existing ciphertext và encryption key migrations được đánh giá riêng.
- [ ] Backup/restore/DR không khôi phục secret đã bị compromise.

### 26.4. Consumers và cutover

- [ ] Có inventory web API, worker, cron, serverless, DR, regions, partner.
- [ ] Biết refresh semantics: env/restart, mounts, sidecars, caches, SDK.
- [ ] New version thực được app/process sử dụng, không chỉ xuất hiện trong vault.
- [ ] New credential thực hiện đúng functional flows.
- [ ] All expected consumers đã được xác minh.
- [ ] Old-key usage sau cutover được điều tra.
- [ ] Dual-key overlap có deadline và owner.
- [ ] Với active misuse, không chờ zero-downtime để revoke.
- [ ] JWT/JWKS/session/introspection propagation đã được xem xét.
- [ ] 401/403/retry/backlog/connection errors được theo dõi.
- [ ] Rollback code không tái kích hoạt old key.
- [ ] Không tự fallback sang local config có compromised secret.
- [ ] Rotation retries và duplicate operations có idempotency.

### 26.5. Injection root cause

- [ ] Đã xác định source → interpreter/tool → secret disclosure path.
- [ ] SQL queries parameterize values và allowlist identifiers.
- [ ] NoSQL filters được dựng từ typed DTO, không raw JSON operators.
- [ ] OS processes dùng fixed executable, arguments array, restricted rights.
- [ ] LDAP filter escaping/DN và XPath binding đúng context.
- [ ] Untrusted text không compile thành template source.
- [ ] HTML/DOM text và rich HTML sanitizer dùng đúng output context.
- [ ] XML parser vô hiệu external resolution ngoài policy.
- [ ] Error responses/logs/CI không xuất stack và secrets.
- [ ] Agent retrieved content luôn low trust, tool gate authz độc lập.
- [ ] Tool URL/recipient/file/tenant restrictions được enforce.
- [ ] Traces/memory/search index không giữ raw exposed secrets ngoài policy.
- [ ] Root cause fix bao phủ workers/exports/cached paths, không chỉ controller.
- [ ] Có regression test canary secret và zero unauthorized side effects.

### 26.6. Verification và closure

- [ ] Old key invalid tại issuer theo evidence.
- [ ] Old key không còn được resource verifiers chấp nhận theo policy.
- [ ] Active sessions/caches bị ảnh hưởng đã được xử lý.
- [ ] New credential functional với least privilege.
- [ ] Consumer inventory đầy đủ/được ký xác nhận.
- [ ] Tác động dữ liệu, access attempts và gaps đã được đánh giá.
- [ ] Evidence references có reviewer independent validation.
- [ ] Không khẳng định zero misuse nếu audit visibility không đủ.
- [ ] Monitoring còn chạy và có triggers mở lại incident.
- [ ] Tool/CI/secret usage tests ở môi trường được cấp quyền.
- [ ] Telemetry outage không làm enforcement fail open.
- [ ] Root cause fix và replacement đều đạt, không chỉ một nhánh.
- [ ] Customer/partner/internal notifications được đánh giá.
- [ ] Incident commander đã sign off sau khi đủ các điều kiện.
- [ ] Postmortem nêu prevention: least privilege, short-lived keys, safe APIs.
- [ ] Action owners, deadlines và periodic rotation drills được ghi.
- [ ] QA học thuật chuyên môn thuộc Step 6; Step 4 chỉ viết/readback/status.

## 27. Những ngộ nhận thường gặp khi rotate exposed credential

### “Xóa secret khỏi file cấu hình là đã thu hồi”

Không. Xóa cấu hình chỉ làm consumer không dùng secret tại chỗ ấy. **Issuer/resource server có thể vẫn chấp nhận key cũ**, và attacker đã có bản sao có thể tiếp tục sử dụng.

### “Đã cấp key mới thì old key chắc chắn mất hiệu lực”

Không. Nhiều provider cho phép nhiều keys cùng active. Phải revoke/disable old identifier và kiểm chứng tại verifier; dual-key overlap chỉ được dùng theo deadline và mức rủi ro.

### “Luôn tạo key mới trước, sau đó mới revoke old”

Không trong active abuse hoặc high-privilege compromise. Emergency revocation có thể phải thực hiện **trước cutover**, chấp nhận tạm dừng integration.

### “Đã đổi database password thì mọi session cũ bị đóng”

Không được giả định. Một số database giữ existing connections đã xác thực; cần provider-specific session termination/pool drain.

### “JWT có exp thì có thể xóa token ngay từ database”

Với stateless signed JWT, không có server-side state check/denylist thì token có thể vẫn được verifier chấp nhận đến exp. Nếu signing key bị lộ, cần xử lý trust của verifier/JWKS và token/session impact.

### “Thêm kid mới trong JWKS nghĩa là kid cũ bị vô hiệu”

Không. Verifier có thể tiếp tục chấp nhận old public key, và caches có thể giữ nó. Key rollover thông thường khác incident key-compromise rollover.

### “Refresh token bị revoke nghĩa là mọi access token lập tức invalid”

Không nhất thiết. Access tokens đã cấp có thể còn hiệu lực tùy provider, TTL và resource-server revocation model.

### “Log out browser đã revoke session ở mọi API”

Không. Xóa cookie trên client khác với invalidate server-side session hoặc token family. Phải xác định authentication architecture.

### “Bật MFA giải quyết mọi mật khẩu bị lộ”

MFA hỗ trợ ngăn đăng nhập mới trong một số trường hợp, nhưng session hijacking, API keys, app passwords hoặc refresh tokens có thể cần xử lý riêng.

### “SSH private key mới đã chặn attacker có private key cũ”

Không nếu public key cũ vẫn nằm trong trust/authorized_keys. Phải gỡ hoặc revoke old authorization.

### “TLS certificate reissue làm mọi client từ chối cert cũ ngay”

Không đảm bảo. Certificate revocation checks và propagation khác nhau; cần có issuer/CA policy và đánh giá residual risk.

### “Rotate KMS alias tức là dữ liệu mã hóa trước đó không đọc được bằng key cũ”

Không. Key version cũ có thể vẫn decrypt ciphertext trước đó. Nếu DEK plaintext bị lộ, rewrap KEK chưa đủ thay thế re-encryption dữ liệu bị ảnh hưởng.

### “Chỉ cần sửa SQL injection thì token bị lộ sẽ an toàn”

Không. Credential đã bị sao chép vẫn có thể được dùng qua API bình thường. Cần revoke/rotate riêng.

### “Chỉ cần rotate token thì root cause injection không còn đáng lo”

Không. Đường lỗi cũ có thể tiếp tục lộ replacement secret hoặc dữ liệu khác. Incident phải có root-cause remediation.

### “Read-only key không đáng xử lý”

Không. Read-only key có thể lộ PII, credentials khác hoặc truy vấn data nhiều tenants; query cost cũng có thể làm hệ thống quá tải.

### “Key trong staging log không ảnh hưởng production”

Không nếu key được reuse, staging có trust path tới production hoặc service principal có quyền rộng. Đánh giá effective permissions.

### “IP allowlist làm key bị lộ trở lại bí mật”

Không. IP/VPC restriction là compensating control; key vẫn mất confidentiality và có thể bị dùng nếu attacker có foothold phù hợp.

### “Không thấy misuse trong logs nghĩa là chắc chắn chưa có ai dùng key”

Không nếu log visibility, retention, clocks, sampling hoặc access paths không đầy đủ. Báo độ chắc chắn theo evidence thay vì khẳng định zero.

### “Muốn làm forensics phải giữ key sống lâu”

Không. Có thể thu thập issuer status và log metadata song song containment; không giữ credential có nguy cơ cao active chỉ để quan sát thêm nếu gây hại.

### “Dán token vào ticket để các nhóm kiểm tra sẽ an toàn hơn”

Không. Tạo thêm bản sao và người được xem. Dùng key ID, version và restricted evidence store.

### “Secret manager v2 nghĩa là mọi pod đã chạy v2”

Không. Process env, SDK cache, sidecar mount và worker còn có thể dùng v1. Cần runtime/issuer evidence.

### “Một canary khỏe nghĩa là rollout đã hoàn tất”

Không. Có thể còn cron, DR, vùng khác hoặc long-lived connections dùng old key. Inventory completeness mới quan trọng.

### “Khi rollback, dùng lại compromised secret cũ cho ổn định”

Không. Rollback code có thể hợp lệ, nhưng không được tự re-enable secret đã lộ. Có thể cấp replacement mới hoặc tạm pause service.

### “Prompt injection detector có thể thay tool authorization”

Không. Một retrieved document có thể không bị detector phát hiện nhưng vẫn đề nghị export secret. Policy gate phải kiểm tra user intent, scope, URL và recipients độc lập.

### “Key đã rotate nên dữ liệu đã bị đọc trước đó không còn rò rỉ”

Không. Rotation ngăn tái sử dụng quyền sau đó, **không đảo ngược disclosure**. Cần đánh giá data impact, privacy và các obligations liên quan.

### “Bảo vệ chỉ cần blacklist secret value trong log”

Không. Raw secret có thể xuất hiện dưới encoding khác, trong traces/artifacts hoặc key mới. Nên data minimization, no-secret logging patterns và redaction theo architecture.

### “Hash old secret để tạo new secret là cách rotate tốt”

Không. Cần sinh key/secret mới bằng issuer hoặc approved CSPRNG/KMS, độc lập và đúng contract/entropy.

### “Scanner không thấy secret nữa nghĩa là incident đã đóng”

Không. Scanner là một tín hiệu. Phải có evidence về revocation, verifier invalidity, functional cutover, root cause và impact review.

### “Một lệnh rotate của provider làm tất cả thứ khác tự cập nhật”

Không. Provider API có thể chỉ tạo key version mới, không rollout consumers hoặc revoke old. Phải hiểu contract của provider/secret manager.

### “Một sự cố credential nào cũng nên cưỡng chế đổi toàn bộ keys toàn công ty”

Không. Rotate theo evidence và blast radius, tránh gián đoạn không cần thiết; khi principal hoặc trust root bị compromise diện rộng có thể cần broad response. Quyết định dựa trên risk và authorization.

## 28. Câu hỏi tự đánh giá

**Câu 1. Rotate exposed credential là gì?**

**Trả lời:** Là quy trình xác định credential bị lộ, giới hạn tác động, cấp/thay thế khi cần, thu hồi credential cũ tại issuer, chuyển consumers và xác minh old key không còn dùng được. Nó còn cần sửa root cause để tránh tái lộ.

**Câu 2. Vì sao vá SQL injection không đủ sau khi lộ API key?**

**Trả lời:** Bản sao key đã bị lấy vẫn có thể xác thực qua API hợp lệ. Vá sink chặn lỗ hổng gốc, còn revoke/rotate chặn key tiếp tục được dùng.

**Câu 3. Khi nào nên revoke ngay trước khi cấp replacement?**

**Trả lời:** Khi có active misuse, credential có quyền cao hoặc rủi ro không thể chờ. Có thể chấp nhận downtime theo incident authority; zero-downtime rollout không được ưu tiên hơn containment trong mọi tình huống.

**Câu 4. Issuer khác secret manager thế nào?**

**Trả lời:** Issuer/resource server quyết định credential được chấp nhận hay không. Secret manager lưu và phân phối version; xóa v1 khỏi vault không nhất thiết làm key v1 mất hiệu lực tại issuer.

**Câu 5. Vì sao cần key ID/fingerprint trong incident record?**

**Trả lời:** Để nhận diện old/new credential, scope, usage và revoke events mà không phải chia sẻ raw secret value.

**Câu 6. Exposure confirmed khác misuse confirmed thế nào?**

**Trả lời:** Exposure confirmed nghĩa là key có thể bị attacker đọc; misuse confirmed có thêm bằng chứng key đã được sử dụng trái quyền. Không có misuse log không loại trừ exposure.

**Câu 7. Vì sao một secret test có thể phải xử lý như production?**

**Trả lời:** Nếu thực tế nó có quyền production, truy các resource quan trọng hoặc có thể assume role, blast radius được xác định bởi quyền thực, không bởi tên secret.

**Câu 8. Database password đổi có tự ngắt old sessions không?**

**Trả lời:** Không được mặc định. Tùy database, connections đã xác thực có thể tiếp tục. Cần pool drain/terminate sessions theo provider khi containment đòi hỏi.

**Câu 9. Vì sao API key v2 hoạt động chưa đủ để đóng rotation?**

**Trả lời:** V1 vẫn có thể active tại issuer hoặc verifier cache; các consumers khác chưa chuyển; injection path có thể tiếp tục lộ v2.

**Câu 10. OAuth access token và refresh token khác gì khi bị lộ?**

**Trả lời:** Access token dùng để truy resource trong một thời hạn; refresh token có thể mint access tokens mới. Khi refresh token compromise, revoke grant/family và xem access tokens/sessions đã phát theo provider.

**Câu 11. Stateless JWT có thể revoke ngay bằng cách xóa một DB row không?**

**Trả lời:** Không nếu verifier chỉ kiểm chữ ký và expiry mà không tra state/denylist. Phải kiểm tra revocation architecture hoặc key trust/expiry.

**Câu 12. Key rollover JWT bình thường khác compromised signing key thế nào?**

**Trả lời:** Trong rollover bình thường có thể giữ old verification key để token cũ hết hạn. Khi private signing key bị lộ, tiếp tục tin old key có thể cho token giả mạo được chấp nhận; cần hạn chế trust sớm.

**Câu 13. Vì sao JWKS cache quan trọng?**

**Trả lời:** Một verifier có thể cache old public key ngay cả khi issuer đã gỡ, nên old signatures vẫn được chấp nhận. Cần đo propagation/refresh và xử lý theo risk.

**Câu 14. Khi SSH private key lộ, phải xử lý nơi nào ngoài máy client?**

**Trả lời:** Gỡ/revoke trust của public key cũ ở servers/CA, kiểm tra authorized_keys, active sessions và quyền user; chỉ thay private key local không đủ.

**Câu 15. Vì sao TLS cert reissue chưa chứng minh old cert mất hiệu lực với mọi client?**

**Trả lời:** Revocation checking của clients có thể không đồng nhất hoặc cập nhật chậm. Cần xử lý trust, deployment và residual risk theo CA/client ecosystem.

**Câu 16. Rotate KEK khác re-encrypt dữ liệu như thế nào?**

**Trả lời:** KEK rotation/rewrap có thể chỉ thay key bảo vệ DEKs. Nếu DEK plaintext bị lộ, có thể phải re-encrypt dữ liệu bằng DEK mới; việc đổi alias không xóa disclosure cũ.

**Câu 17. Vì sao MFA không thay session invalidation?**

**Trả lời:** Một session hoặc API token đã bị đánh cắp có thể bypass bước đăng nhập lại dùng MFA. Phải xử lý tokens/sessions riêng.

**Câu 18. Nếu secret ở Git history thì xóa commit có đủ không?**

**Trả lời:** Không. Clones/forks/caches có thể còn bản sao và key vẫn được issuer chấp nhận. Revoke tại issuer trước; cleanup history là bước bổ sung theo policy.

**Câu 19. Khi một CI pipeline làm lộ key, cần kiểm tra gì?**

**Trả lời:** Issuer revoke, CI permissions, job logs/artifacts/caches, build images, deployment variables, secret store, workflows có thể đọc secret và việc key mới không xuất hiện lại trong output.

**Câu 20. Vì sao một container có thể vẫn dùng old key sau khi secret manager đổi v2?**

**Trả lời:** Process environment, mounts, SDK credentials cache hoặc sidecar refresh có thể chưa cập nhật. Cần xác minh runtime, restart/rollout và issuer usage.

**Câu 21. Dual-key overlap có rủi ro gì?**

**Trả lời:** Old exposed key vẫn active trong thời gian overlap và attacker có thể tiếp tục dùng. Cần deadline, monitoring và emergency revoke nếu có active abuse.

**Câu 22. Một rollback an toàn sau rotation phải tránh điều gì?**

**Trả lời:** Không bật lại compromised key, không restore old alias/version hoặc container image có embedded secret, không bỏ authz/telemetry controls để “chạy lại”.

**Câu 23. Nếu cloud key có thể assume role, vì sao chỉ revoke key gốc chưa chắc đủ?**

**Trả lời:** Derived sessions/tokens hoặc roles có thể còn hiệu lực; phải đánh giá chúng cùng policy changes và persistence do attacker tạo.

**Câu 24. Prompt injection có thể dẫn tới lộ credential bằng cách nào?**

**Trả lời:** External text có thể ảnh hưởng model đề xuất tool read/export, nếu tool handler cho quyền đọc secret/gửi network ngoài intent. Cần revoke key bị lộ và sửa capability/authorization gate.

**Câu 25. Vì sao không nên lưu replacement secret trong LLM prompt để agent sử dụng?**

**Trả lời:** Prompt, context, traces và memory có thể bị đọc hoặc thao túng bởi low-trust content. Credential nên được inject tại privileged tool runtime từ secret manager theo quyền, không như conversational data.

**Câu 26. Những bằng chứng nào quan trọng nhất để xác minh đã revoke?**

**Trả lời:** Issuer key status/events, verifier behavior/caches, active session state và access logs theo ID/time. Dùng metadata/restricted tests, không phát tán raw credential để thử bừa bãi.

**Câu 27. Vì sao response HTTP 4xx không đủ chứng minh remediation?**

**Trả lời:** Hệ thống có thể đã ghi dữ liệu, gọi process, gửi email hoặc log secret trước khi trả lỗi. Test cần đo side effects và output sinks.

**Câu 28. Cần ghi gì trong incident report thay vì raw secret?**

**Trả lời:** Credential logical name, non-secret key ID/fingerprint, issuer, principal, scopes, versions, exposure window, status, approval và evidence references. Raw evidence nếu cần phải nằm trong restricted store.

**Câu 29. Điều kiện đóng incident gồm những gì?**

**Trả lời:** Old credentials invalid, new credentials hoạt động với quyền phù hợp, consumers được cập nhật, injection root cause chặn được tái lộ, access/data impact được điều tra và owner/incident commander chấp thuận theo evidence.

**Câu 30. Ba nguyên tắc quan trọng nhất là gì?**

**Trả lời:** **(1)** Contain/revoke kịp thời tại issuer và kiểm tra verifiers, không chỉ thay config. **(2)** Thay secret bằng key mới hẹp quyền, chuyển đầy đủ consumers mà không tái dùng old key. **(3)** Vá root cause injection, điều tra impact và chỉ đóng incident dựa trên bằng chứng.

## Kết luận

**Rotate exposed credential là một chu trình ứng phó sự cố, không phải thao tác đổi một biến môi trường.** Một bản sao key bị lộ có thể tồn tại ngoài ứng dụng sau khi lỗ hổng SQL/NoSQL injection, OS command injection, SSTI, XSS hoặc prompt injection đã được sửa. Vì vậy phải vừa **chặn việc dùng secret cũ**, vừa **chặn đường làm lộ secret mới**.

Thứ tự xử lý phụ thuộc rủi ro: khi có active abuse hoặc credential quyền cao, **revoke/cô lập khẩn cấp** có thể đi trước khôi phục dịch vụ; khi không có dấu hiệu đang khai thác và issuer hỗ trợ dual-key, có thể triển khai replacement rồi revoke old key với thời hạn rõ. Ở mọi nhánh, phải hiểu issuer, verifiers, token/session caches, consumers, quyền của principal, phiên kết nối cũ và khả năng replay/derived credentials.

Điều kiện hoàn tất không phải một dòng “rotation successful” trên dashboard, mà là tập bằng chứng: **old credential không còn được chấp nhận, new credential hoạt động đúng quyền, mọi workload quan trọng đã chuyển, root cause injection đã được sửa và tác động dữ liệu đã được đánh giá minh bạch trong giới hạn visibility**. Thiết kế least privilege, short-lived credentials, safe interpreter APIs, bảo vệ secrets trong logs/CI/AI tools và các bài kiểm thử hồi quy giúp giảm xác suất phải lặp lại sự cố tương tự.



















