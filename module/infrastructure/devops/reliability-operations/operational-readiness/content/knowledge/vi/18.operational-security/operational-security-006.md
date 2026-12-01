# Kiểm chứng nhật ký kiểm toán và khả năng truy vết thay đổi

Khi một cấu hình production bị thay đổi, một quyền quản trị được cấp hoặc một dữ liệu nghiệp vụ bị sửa, đội vận hành cần trả lời được ai đã thực hiện, thao tác nào đã xảy ra, tác động tới tài nguyên nào, thay đổi được phê duyệt ra sao và bằng chứng có còn đáng tin cậy hay không. Nếu nhật ký chỉ ghi một dòng chung chung như “configuration updated”, tổ chức có thể biết đã có thay đổi nhưng không thể tái dựng đầy đủ sự kiện hoặc xác định trách nhiệm.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá mức sẵn sàng vận hành bao gồm quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố. Nhật ký kiểm toán (audit log) và khả năng truy vết thay đổi là bằng chứng quan trọng để vận hành an toàn: chúng hỗ trợ điều tra sự cố, phát hiện thao tác đặc quyền, xác nhận thay đổi theo quy trình và chứng minh trạng thái hệ thống tại một thời điểm.

Bài học này hướng dẫn cách phân biệt audit log với log vận hành, thiết kế sự kiện có thể quy trách nhiệm, bao phủ các nguồn thay đổi, bảo vệ tính toàn vẹn của nhật ký, quản lý quyền và retention, kiểm thử pipeline thu thập, điều tra chuỗi thay đổi và chuẩn bị bằng chứng cho Operational Readiness Review (ORR).

## 1. Nhật ký kiểm toán chứng minh điều gì?

Audit log là bản ghi có cấu trúc về một hành động hoặc sự kiện có ý nghĩa đối với bảo mật, quyền truy cập, cấu hình, dữ liệu hoặc trạng thái kiểm soát của hệ thống. Mục đích chính là tạo bằng chứng đáng tin cậy để trả lời các câu hỏi về trách nhiệm, trình tự, phạm vi và kết quả của hành động.

Một audit event hữu ích cần trả lời được:

- Ai hoặc thành phần nào khởi tạo hành động?
- Danh tính nào thực sự được dùng để thực hiện hành động?
- Hành động gì đã xảy ra và xảy ra trên tài nguyên nào?
- Hành động được yêu cầu, được cho phép, bị từ chối hay đã hoàn tất?
- Khi nào sự kiện xảy ra và hệ thống nào ghi nhận?
- Thay đổi thuộc yêu cầu, incident hoặc change record nào?
- Có approval hoặc policy decision nào liên quan?
- Bằng chứng có bị sửa, xóa hoặc mất trong quá trình thu thập không?

Audit log có thể phục vụ điều tra bảo mật, phân tích nguyên nhân, kiểm toán thay đổi, đối soát quyền, chứng minh tuân thủ và tái dựng timeline sự cố. Nó không tự động chứng minh rằng hành động là hợp lệ về mặt nghiệp vụ; cần đối chiếu với policy, approval và trạng thái mong muốn.

### Phân biệt audit log và operational log

| Loại log | Mục đích | Ví dụ |
|---|---|---|
| Operational/application log | Chẩn đoán hành vi và lỗi của ứng dụng | Request timeout, query chậm, worker retry |
| Security log | Phát hiện và điều tra hoạt động liên quan bảo mật | Login thất bại, policy deny, suspicious access |
| Audit log | Ghi lại hành động có ý nghĩa trách nhiệm và thay đổi trạng thái | Cấp role, sửa policy, thay đổi cấu hình, xóa tài nguyên |
| Access log | Ghi nhận truy cập vào endpoint hoặc tài nguyên | HTTP method, route, status, client identity |
| Change/deployment record | Ghi yêu cầu, phê duyệt, kế hoạch và kết quả thay đổi | Change ticket, release ID, approval, rollout status |

Các loại dữ liệu có thể được lưu cùng nền tảng, nhưng cần phân biệt mục đích, schema, quyền truy cập và retention. Một dòng application log không thay thế audit event nếu thiếu actor, target, outcome hoặc bảo đảm tính toàn vẹn.

### Sự kiện được yêu cầu và sự kiện thực sự thành công

Nên phân biệt ít nhất:

- Hành động được yêu cầu.
- Quyết định xác thực và phân quyền.
- Hành động được thực thi.
- Kết quả cuối cùng hoặc trạng thái thất bại.

Ví dụ, một bản ghi “role assignment requested” không chứng minh quyền đã được cấp. Để điều tra chính xác, cần có event kết quả hoặc trạng thái cuối của thao tác. Tương tự, một lệnh xóa tài nguyên có thể được chấp nhận nhưng thất bại ở bước thực thi.

## 2. Xác định rủi ro và phạm vi cần audit

Không phải mọi thao tác đều cần cùng mức chi tiết. Hãy bắt đầu từ rủi ro: hành động nào có thể làm thay đổi quyền, dữ liệu, tính sẵn sàng, cấu hình bảo mật hoặc khả năng phục hồi?

### Các nhóm sự kiện quan trọng

- Authentication: đăng nhập thành công/thất bại, MFA, session, token issuance/revocation.
- Authorization: cấp/thu hồi role, thay đổi policy, permission grant/deny và thay đổi nhóm.
- Privileged access: sử dụng break-glass, elevation, impersonation và thao tác admin.
- Configuration: thay đổi feature flag, routing, timeout, network policy và runtime setting.
- Infrastructure/control plane: tạo, sửa, xóa resource, firewall, IAM, storage và network.
- Release/deployment: build, artifact promotion, approval, rollout, rollback và thay đổi release.
- Data access/change: truy cập dữ liệu nhạy cảm, sửa/xóa record, schema migration và export.
- Secret/key/certificate: đọc secret, rotation, cấp mới, thu hồi và thay đổi policy.
- Backup/recovery: tạo, xóa, restore, thay đổi retention hoặc quyền truy cập backup.
- Security control: thay đổi audit policy, logging configuration, encryption và alert rule.
- Administrative operation: thay đổi tenant, account, quota, ownership hoặc service setting.

### Xác định phạm vi theo tài sản và trust boundary

Lập danh sách hệ thống có thể tạo hoặc làm thay đổi trạng thái:

- Cloud account, subscription/project và control plane.
- Identity provider, directory, IAM và privileged access management.
- Kubernetes API server, cluster control plane và admission policy.
- CI/CD platform, source repository và artifact registry.
- Database, data warehouse, object storage và message broker.
- Secret manager, KMS, PKI và certificate authority.
- DNS, load balancer, firewall, service mesh và network control.
- Ứng dụng có chức năng quản trị hoặc cập nhật dữ liệu nghiệp vụ.
- Backup vault, log platform và hệ thống lưu audit.

Với mỗi nguồn, xác định event nào được phát, nơi thu thập, owner, mức độ quan trọng và cách kiểm tra rằng sự kiện không bị bỏ sót.

### Xác định hành động bắt buộc ghi nhận

Một ma trận audit có thể gồm:

| Hành động | Actor/target cần biết | Kết quả cần ghi |
|---|---|---|
| Cấp quyền admin | Người yêu cầu, approver, principal được cấp | Grant thành công/thất bại, role và scope |
| Sửa network policy | Identity, cluster/account, policy resource | Giá trị thay đổi, version và kết quả áp dụng |
| Deploy release | Pipeline identity, approver, service và artifact | Release ID, digest, môi trường và rollout result |
| Truy cập secret | Workload/user, secret reference và key version | Allow/deny, purpose hoặc policy decision |
| Sửa dữ liệu critical | Actor/service, record reference và operation | Kết quả, change/operation ID và audit reference |
| Restore backup | Người thực hiện, backup point và target | Approval, restore job, thời gian và validation result |
| Thay đổi audit policy | Actor, policy và destination | Giá trị cũ/mới, approval và trạng thái thu thập |

Đối với hành động có rủi ro cao, cần ghi cả lần bị từ chối. Các lần truy cập không thành công có thể cho thấy hành vi dò quét, lạm dụng quyền hoặc cấu hình sai.

## 3. Thiết kế schema audit event

Schema thống nhất giúp kết hợp sự kiện từ nhiều nguồn và truy vấn một thay đổi xuyên suốt. Tên field có thể khác nhau theo nền tảng, nhưng ý nghĩa phải được chuẩn hóa và có tài liệu.

### Các trường cơ bản

| Trường | Ý nghĩa |
|---|---|
| event_id | ID duy nhất của sự kiện, hỗ trợ deduplication |
| event_time | Thời điểm hành động xảy ra theo nguồn phát |
| observed_time | Thời điểm hệ thống thu thập/nhận sự kiện |
| actor | Danh tính khởi tạo hành động |
| effective_principal | Danh tính thực sự có quyền thực hiện |
| actor_type | Human, service, workload, automation hoặc system |
| action | Hành động chuẩn hóa, ví dụ iam.role.grant |
| target | Tài nguyên bị tác động, gồm loại và định danh phù hợp |
| outcome | Success, failure, denied, partial hoặc pending |
| source | Hệ thống, service, account, cluster hoặc component phát sự kiện |
| reason | Lý do hoặc mục đích đã được cung cấp, nếu có |
| change_id | Change/incident/request ID liên quan |
| approval_ref | Tham chiếu approval hoặc policy decision |
| request_id/trace_id | Liên kết với request và telemetry |
| before/after | Thay đổi trước/sau trong phạm vi được phép ghi |
| client_context | Nguồn truy cập, session hoặc network context phù hợp |

### Actor và effective identity

Trong hệ thống tự động, người yêu cầu và danh tính thực thi có thể khác nhau. Ví dụ, một kỹ sư phê duyệt release, pipeline identity triển khai artifact và Kubernetes service account cập nhật workload. Cần ghi được chuỗi này để không quy toàn bộ hành động cho một tài khoản máy.

Với impersonation hoặc delegated access, ghi actor ban đầu, principal được giả lập, phạm vi delegation và lý do. Không chỉ ghi tên tài khoản cuối cùng nếu điều đó làm mất dấu người khởi tạo hành động.

### Action và target có cấu trúc

Action nên dùng tên ổn định, có thể nhóm và không chứa giá trị động. Target cần cho biết loại tài nguyên và định danh đủ để tìm đúng đối tượng. Tránh chỉ ghi message tự do như “user changed settings”.

Ví dụ:

~~~json
{
  "event_id": "evt-01J8X...",
  "event_time": "2026-12-01T10:15:30.421Z",
  "observed_time": "2026-12-01T10:15:30.610Z",
  "actor": {
    "id": "user-ref-284",
    "type": "human"
  },
  "effective_principal": "iam:role/platform-admin",
  "action": "iam.role.grant",
  "target": {
    "type": "service-account",
    "id": "orders-prod-worker"
  },
  "outcome": "success",
  "source": "identity-control-plane",
  "change_id": "CHG-4821",
  "approval_ref": "APR-1902",
  "request_id": "req-7d8c"
}
~~~

Đây là ví dụ schema minh họa. Không đưa secret, token hoặc dữ liệu cá nhân thô vào event. Dùng reference có kiểm soát truy cập khi cần liên kết tới hồ sơ người dùng hoặc change record.

### Ghi before/after một cách an toàn

Với thay đổi cấu hình hoặc policy, giá trị trước/sau giúp điều tra chính xác. Tuy nhiên:

- Chỉ ghi field cần thiết để giải thích thay đổi.
- Mask hoặc loại bỏ secret, credential và dữ liệu cá nhân.
- Với dữ liệu lớn, lưu version/hash/reference thay vì sao chép toàn bộ payload.
- Ghi rõ thao tác là add, remove, replace hay patch.
- Giữ kiểu dữ liệu và semantics để tránh so sánh sai.

Audit log không nên trở thành bản sao thứ hai của toàn bộ database. Mục tiêu là bằng chứng thay đổi có kiểm soát.

## 4. Truy vết chuỗi thay đổi từ yêu cầu tới trạng thái production

Một thay đổi thường đi qua nhiều hệ thống: yêu cầu, review, approval, pipeline, deployment platform và runtime. Traceability là khả năng nối các bước đó bằng ID và bằng chứng.

### Chuỗi thay đổi tham khảo

~~~mermaid
flowchart LR
    A[Change request] --> B[Review và approval]
    B --> C[Commit hoặc cấu hình được version hóa]
    C --> D[CI build và kiểm tra]
    D --> E[Artifact digest]
    E --> F[Deployment event]
    F --> G[Runtime/configuration change]
    G --> H[Verification và sign-off]
~~~

Với mỗi bước, giữ các tham chiếu:

- Change/request ID.
- Pull request hoặc commit ID.
- Reviewer và approver.
- Pipeline run ID.
- Artifact version/digest.
- Deployment ID và target environment.
- Runtime resource/version.
- Kết quả kiểm tra sau thay đổi.
- Incident ID nếu thay đổi được thực hiện trong sự cố.

Không phải mọi thay đổi đều bắt đầu từ pipeline. Thao tác console, API trực tiếp, SQL thủ công hoặc break-glass cần có audit event riêng và liên kết tới change/incident record. Nếu thay đổi khẩn cấp không có approval trước, ghi lý do và yêu cầu review hậu kiểm theo chính sách.

### Phân biệt desired state và actual state

Repository/IaC mô tả trạng thái mong muốn; audit event ghi lại thao tác; runtime inventory hoặc configuration snapshot cho biết trạng thái thực tế. Ba nguồn cần được đối chiếu.

Ví dụ, commit có thể khai báo firewall rule mới nhưng deployment thất bại. Ngược lại, một kỹ sư có thể thay đổi firewall trực tiếp ngoài IaC. Nếu chỉ kiểm tra repository, đội ngũ không phát hiện được drift.

Hãy duy trì:

- Version/commit mong muốn.
- Trạng thái thực tế đã áp dụng.
- Audit event về ai/điều gì đã thay đổi.
- Kết quả drift detection.
- Quyết định đưa thay đổi thủ công về IaC hoặc chấp nhận ngoại lệ.

### Change correlation

Change ID nên được truyền vào pipeline, deployment metadata và audit event nếu nền tảng hỗ trợ. Nếu không thể truyền xuyên suốt, cần mapping rõ ràng giữa các ID để truy vấn được toàn bộ chuỗi.

Không dùng một ID duy nhất cho mọi request hoặc mọi lần deploy. Mỗi event cần event ID riêng; change ID là khóa liên kết tới cùng một yêu cầu thay đổi.

## 5. Bảo đảm tính toàn vẹn và chống sửa/xóa audit log

Audit log chỉ có giá trị khi người có động cơ thay đổi bằng chứng không thể âm thầm sửa hoặc xóa nó. Đặc biệt, admin của workload không nên đồng thời có quyền kiểm soát toàn bộ nơi lưu audit của chính workload đó.

### Phân tách miền quản trị

Thiết kế nên cân nhắc:

- Gửi log tới account/project hoặc security boundary độc lập.
- Quyền ghi log tách khỏi quyền đọc, truy vấn và xóa.
- Workload producer không có quyền xóa log đã thu thập.
- Admin production không thể tự thay đổi retention hoặc audit policy mà không tạo dấu vết độc lập.
- Break-glass cho log platform được kiểm soát kép và audit riêng.
- Bản sao hoặc archive được lưu ngoài miền lỗi của hệ thống nguồn.

### Append-only và immutable storage

Có thể dùng storage append-only, WORM, object lock hoặc retention lock theo khả năng nền tảng. Cần xác định:

- Log có thể được append nhưng không bị sửa/xóa trong thời hạn nào?
- Ai có quyền thay đổi retention hoặc legal hold?
- Có thể xóa toàn bộ bucket/account bằng một identity không?
- Bản sao có độc lập với key và admin của hệ thống nguồn không?
- Cách xử lý khi log chứa dữ liệu cần xóa theo chính sách?

Immutability cần được kiểm thử bằng permission và thao tác thực tế trong môi trường phù hợp. Chỉ bật một setting mà chưa xác minh quyền quản trị không đủ chứng minh khả năng chống sửa/xóa.

### Hash chain và chữ ký

Một số hệ thống có thể dùng hash chain, signed manifest hoặc chữ ký số để phát hiện thay đổi:

- Mỗi batch/event được gắn checksum/hash.
- Hash của bản ghi có thể bao gồm hash trước đó để tạo chuỗi.
- Manifest được ký bằng key được bảo vệ độc lập.
- Người xác minh kiểm tra chữ ký và tính liên tục.

Các cơ chế này hỗ trợ phát hiện sửa đổi, nhưng cần bảo vệ signing key, quản lý rotation và xác minh độc lập. Hash chain không ngăn được người có quyền xóa toàn bộ chuỗi nếu không có anchor hoặc bản sao độc lập.

### Bảo vệ pipeline thu thập

Tính toàn vẹn cần bao phủ cả đường truyền:

- Dùng transport bảo mật và xác thực nguồn gửi.
- Kiểm soát agent/collector identity.
- Ghi nhận event ID, source và ingestion metadata.
- Phát hiện duplicate, out-of-order và gap.
- Có buffer/batch bền vững khi destination tạm thời không khả dụng.
- Cảnh báo khi audit source ngừng gửi hoặc volume giảm bất thường.

Không để một lỗi collector âm thầm làm mất toàn bộ audit event trong thời gian dài.

## 6. Thu thập tập trung và xử lý sự kiện đáng tin cậy

Mỗi nguồn có thể có định dạng và delivery semantics khác nhau. Pipeline cần chuẩn hóa mà vẫn giữ dữ liệu gốc cần thiết cho điều tra.

### Các bước pipeline

1. Nguồn phát audit event.
2. Agent/API/collector nhận event và xác thực nguồn.
3. Buffer hoặc queue giữ event khi downstream chậm.
4. Parser/normalizer chuyển field về schema thống nhất.
5. Redaction loại bỏ dữ liệu không được phép lưu.
6. Enrichment thêm service, account, environment và source metadata.
7. Event được ghi vào kho audit có kiểm soát toàn vẹn.
8. Rule/alert phát hiện hành vi hoặc khoảng trống bất thường.
9. Archive/replication giữ dữ liệu theo retention.

### Không đánh mất semantics của nguồn

Chuẩn hóa không nên loại bỏ field gốc có ý nghĩa. Giữ source event hoặc raw reference theo chính sách để có thể đối chiếu khi parser sai. Ghi parser/schema version và ingestion timestamp để biết event được chuyển đổi bằng quy tắc nào.

### Duplicate và delivery

Một số nguồn gửi lại event khi không nhận acknowledgement. Dùng event ID hoặc source sequence để deduplicate. Nếu nguồn không có ID ổn định, thiết kế khóa tổng hợp có tài liệu và chấp nhận giới hạn.

Không loại bỏ duplicate mà không ghi nhận số lượng. Duplicate tăng bất thường có thể là dấu hiệu retry, collector issue hoặc tấn công. Cũng không giả định event luôn đến đúng thứ tự; dùng source timestamp, sequence number và causal reference để tái dựng.

### Phát hiện mất log

Theo dõi:

- Last event time theo từng source.
- Ingestion lag và buffer utilization.
- Số event nhận, parse lỗi, drop và persist thành công.
- Sequence gap nếu nguồn cung cấp sequence.
- Volume bất thường theo thời gian và theo loại event.
- Collector health và exporter retry.

Một source im lặng có thể là hệ thống không có thay đổi, nhưng cũng có thể audit agent đã dừng. Cần heartbeat hoặc expected-event policy cho nguồn quan trọng để phân biệt.

## 7. Đồng bộ thời gian và dựng timeline

Điều tra thay đổi thường phải ghép sự kiện từ identity provider, CI/CD, cloud control plane, database và ứng dụng. Nếu đồng hồ lệch hoặc timestamp không rõ semantics, timeline có thể sai.

### Các trường thời gian

- **Event time:** thời điểm nguồn ghi nhận hành động.
- **Observed/ingestion time:** thời điểm collector hoặc backend nhận sự kiện.
- **Processing time:** thời điểm pipeline xử lý hoặc chuẩn hóa event.

Lưu timezone rõ ràng, ưu tiên UTC và giữ timestamp gốc. Chênh lệch giữa event time và ingestion time giúp phát hiện trễ pipeline.

### Clock synchronization

- Đồng bộ host, node, container runtime và appliance qua NTP hoặc cơ chế tương đương.
- Theo dõi clock offset/skew.
- Không ghi đè event timestamp bằng thời gian ingestion.
- Ghi source sequence hoặc version khi có thể.
- Dùng request/trace/change ID để bổ sung quan hệ nhân quả.

Timestamp gần nhau không chứng minh hai hành động có quan hệ nhân quả. Với event bất đồng bộ hoặc hệ thống phân tán, cần kết hợp ID, sequence, approval reference và dependency để tái dựng đúng thứ tự.

## 8. Phân quyền truy cập audit log và bảo vệ dữ liệu

Audit log có thể chứa danh tính nhân viên, địa chỉ mạng, tên tài nguyên, thông tin truy cập và chi tiết thay đổi. Quyền truy cập cần đủ để điều tra nhưng không mở rộng quá mức.

### Vai trò truy cập

- Producer: chỉ được gửi event vào endpoint/stream được cấp.
- Platform operator: quản lý pipeline theo quyền giới hạn.
- Investigator/auditor: tìm kiếm và đọc dữ liệu theo phạm vi được phê duyệt.
- Security administrator: quản lý policy và điều tra quyền đặc biệt.
- Retention administrator: quản lý lifecycle/retention theo quy trình tách biệt.

Không cấp quyền sửa/xóa audit record cho người dùng thông thường hoặc chính workload phát sự kiện. Người có quyền quản trị kho log cần được audit độc lập.

### Bảo vệ dữ liệu nhạy cảm

- Không ghi password, access token, private key, session cookie hoặc secret dạng rõ.
- Hạn chế lưu raw request/response chứa dữ liệu cá nhân.
- Mask field nhạy cảm và kiểm soát nội dung before/after.
- Dùng reference thay vì copy dữ liệu hồ sơ nếu đủ cho điều tra.
- Mã hóa khi truyền và khi lưu.
- Giới hạn export/download và ghi audit cho việc truy cập audit log.
- Dùng dữ liệu đã được làm sạch trong môi trường test.

Audit log cần được bảo vệ khỏi cả sửa đổi lẫn truy cập trái phép. Người điều tra chỉ nên nhìn thấy dữ liệu cần thiết cho nhiệm vụ.

## 9. Xác định retention và vòng đời nhật ký

Retention phải cân bằng nhu cầu điều tra, kiểm toán, nghĩa vụ lưu trữ, chi phí và chính sách quyền riêng tư. Không có một thời hạn duy nhất phù hợp cho mọi loại audit event.

### Căn cứ xác định retention

- Mức độ quan trọng của hệ thống và loại hành động.
- Thời gian có thể phát hiện sự cố muộn.
- Chu kỳ điều tra, kiểm toán và review quyền.
- Yêu cầu hợp đồng, chính sách nội bộ và quy định áp dụng.
- Khả năng lưu trữ, truy vấn và archive.
- Legal hold hoặc yêu cầu bảo toàn bằng chứng.
- Quy trình xóa dữ liệu và xử lý thông tin cá nhân.

### Hot, warm và archive

Có thể phân tầng:

- Hot: dữ liệu gần đây cần truy vấn nhanh khi alert hoặc incident.
- Warm: dữ liệu lịch sử cần truy vấn định kỳ.
- Archive: dữ liệu ít truy cập nhưng cần giữ theo retention.

Kiểm tra khả năng truy xuất archive trong thời gian điều tra cần thiết. Một bản archive không thể lấy lại trong vài ngày có thể không phù hợp cho cuộc điều tra cần phản hồi trong vài giờ.

### Xóa theo policy

Retention policy phải được áp dụng nhất quán và có audit. Legal hold hoặc incident preservation có thể tạm dừng xóa theo thẩm quyền. Khi hết thời hạn, xóa hoặc ẩn danh theo policy; ghi nhận kết quả mà không lưu lại nội dung đã được yêu cầu xóa.

Không để người điều tra tự ý kéo dài retention hoặc sao chép dữ liệu ra nơi cá nhân không được kiểm soát.

## 10. Truy vấn và điều tra một thay đổi

Khi phát hiện cấu hình hoặc quyền không mong muốn, cần tái dựng chuỗi sự kiện từ nhiều nguồn thay vì chỉ tìm một log message.

### Quy trình điều tra

1. Xác định tài nguyên, loại thay đổi và thời gian phát hiện.
2. Tìm audit event theo target ID, action và event time.
3. Xác định actor, effective principal, source và outcome.
4. Tìm change ID, approval reference, incident ID hoặc request ID.
5. Mở change record, pull request, commit và pipeline run liên quan.
6. Kiểm tra artifact digest, deployment event và runtime version.
7. So sánh desired state với actual state.
8. Tìm event trước/sau để xác định trạng thái ban đầu và thay đổi kế tiếp.
9. Đối chiếu log, trace và metric nếu cần xác định tác động.
10. Lưu evidence reference, kết luận, khoảng trống và owner.

### Câu hỏi cần trả lời

- Thay đổi có nằm trong change window đã duyệt không?
- Người thực hiện có đúng role và scope không?
- Approval có trước hành động và thuộc đúng tài nguyên không?
- Artifact/config được triển khai có khớp với commit đã duyệt không?
- Có thao tác console/API ngoài pipeline không?
- Thay đổi có được xác minh sau khi áp dụng không?
- Có hành động tiếp theo hoàn tác hoặc ghi đè thay đổi không?
- Audit pipeline có gap trong khoảng thời gian liên quan không?

### Tránh kết luận vượt quá bằng chứng

Một audit event có thể cho biết credential nào được dùng, nhưng chưa chắc chứng minh cá nhân nào trực tiếp thao tác nếu credential được chia sẻ hoặc bị đánh cắp. Cần kết hợp MFA/session, privileged access record, endpoint context và change approval. Ghi rõ điều gì đã xác nhận, điều gì chỉ là suy luận và bằng chứng còn thiếu.

## 11. Alert và phát hiện hành vi bất thường

Audit event có thể tạo alert theo policy hoặc hành vi. Alert cần gắn với hành động có thể thực hiện, không chỉ tạo thông báo cho mọi thay đổi hợp lệ.

### Các tình huống nên theo dõi

- Cấp quyền admin hoặc privilege escalation ngoài change window.
- Sử dụng break-glass hoặc impersonation.
- Thay đổi IAM, network policy, audit policy hoặc retention.
- Tắt logging, thay destination hoặc giảm phạm vi event.
- Xóa log, backup, key hoặc resource critical.
- Truy cập secret bất thường hoặc ngoài workload identity dự kiến.
- Thay đổi production trực tiếp ngoài pipeline.
- Nhiều lần truy cập bị từ chối hoặc login bất thường.
- Một source quan trọng ngừng phát audit event.
- Ingestion lag, parse failure hoặc event drop vượt ngưỡng.

### Alert cần có ngữ cảnh

Mỗi alert nên chứa:

- Event/action và target.
- Actor/effective principal.
- Source/account/environment.
- Change/approval reference nếu có.
- Thời điểm event và ingestion.
- Link truy vấn các event liên quan.
- Severity, owner và runbook.

Không đưa toàn bộ payload hoặc dữ liệu cá nhân vào notification. Gửi reference có kiểm soát tới hệ thống audit để người được cấp quyền mở chi tiết.

### Giảm false positive

Đối chiếu với change calendar, deployment event, automation identity và policy. Tuy nhiên, một change ID hợp lệ không tự động chứng minh thao tác an toàn; vẫn cần kiểm tra actor, target, scope và kết quả.

## 12. Kiểm chứng khả năng audit end-to-end

Audit readiness phải được kiểm thử bằng hành động có kiểm soát. Việc bật logging hoặc thấy event trong dashboard chưa chứng minh toàn bộ nguồn critical được bao phủ và dữ liệu được bảo vệ.

### Kịch bản kiểm thử

- Cấp và thu hồi một role test; xác minh actor, target, scope và outcome.
- Thực hiện thay đổi cấu hình qua pipeline; nối change ID tới commit, artifact và deployment.
- Thực hiện một thay đổi được phép ngoài pipeline trong môi trường test; xác minh audit phát hiện được nguồn trực tiếp.
- Thử một hành động bị từ chối; xác minh denied event được ghi.
- Thực hiện break-glass test theo quy trình; xác minh approval và audit riêng.
- Tạo thay đổi database/schema test; xác minh actor, target và change reference.
- Đọc một secret test; xác minh event không làm lộ secret value.
- Mô phỏng collector/backend outage; xác minh buffer, retry và cảnh báo gap.
- Tạo duplicate hoặc out-of-order event; xác minh xử lý và giữ provenance.
- Kiểm tra clock offset và chênh lệch event/ingestion time.
- Thử quyền sửa/xóa audit record bằng role không được phép.
- Kiểm tra retention, legal hold và khả năng truy xuất archive.
- Khôi phục hoặc xác minh bản sao audit theo runbook.

### Tiêu chí chấp nhận

- Các hành động critical trong scope đều tạo audit event.
- Event có actor, effective identity, action, target, outcome và timestamp.
- Change/approval/deployment reference có thể liên kết khi áp dụng.
- Hành động bị từ chối và thao tác đặc quyền được ghi nhận.
- Audit event được chuyển tới kho độc lập trong thời gian mục tiêu.
- Gap, drop, parse error và ingestion lag được phát hiện.
- Workload producer không thể sửa/xóa bằng chứng đã lưu.
- Quyền đọc/export/retention được kiểm soát và audit.
- Secret và dữ liệu nhạy cảm được mask.
- Có thể truy vấn và tái dựng một thay đổi end-to-end.

## 13. Runbook khi audit log thiếu hoặc có dấu hiệu bị can thiệp

Nếu audit source im lặng, ingestion lag tăng hoặc phát hiện thay đổi không có bằng chứng, cần xử lý như một vấn đề vận hành và bảo mật.

1. Xác định source, thời gian cuối có event và phạm vi tài nguyên liên quan.
2. Kiểm tra agent/collector, network, buffer, credential và destination.
3. Kiểm tra audit policy có bị thay đổi hoặc tắt không.
4. Đối chiếu event source với ingestion count, sequence và archive.
5. Bảo toàn log, snapshot và evidence liên quan theo incident procedure.
6. Xác định thay đổi nào có thể xảy ra trong khoảng trống.
7. Kiểm tra actor, privileged session, change record và runtime state.
8. Escalate security/incident owner nếu có dấu hiệu sửa/xóa hoặc truy cập trái phép.
9. Khôi phục pipeline hoặc policy bằng quy trình được phê duyệt.
10. Xác minh event mới được thu thập và ghi nhận khoảng trống chưa thể khôi phục.
11. Ghi timeline, impact, evidence reference và corrective action.

Không tự ý xóa, sửa hoặc tái tạo audit event để làm cho timeline liền mạch. Nếu thiếu bằng chứng, ghi rõ khoảng trống và mức độ ảnh hưởng tới kết luận.

## 14. Ví dụ: truy vết thay đổi quyền production

Giả sử một service account bất ngờ có quyền đọc secret của payment worker. Alert từ IAM báo role binding mới. Người trực cần xác định đây là thay đổi hợp lệ hay hành động trái phép.

Quy trình:

1. Mở audit event và xác định actor, effective principal, target service account, role và scope.
2. Dùng change ID để tìm approval và lý do thay đổi.
3. Kiểm tra pull request/IaC commit có khai báo role binding này không.
4. Tìm pipeline run, artifact/config version và deployment event.
5. Đối chiếu actual IAM state với desired state trong repository.
6. Kiểm tra secret access audit để xác định service account đã đọc secret hay chưa.
7. Xác minh event được ghi từ IAM control plane và bản sao đã tới kho audit độc lập.
8. Nếu không có approval hoặc thay đổi ngoài IaC, kích hoạt incident/security runbook, hạn chế quyền theo thẩm quyền và bảo toàn bằng chứng.
9. Sau xử lý, xác minh role binding đã ở trạng thái mong muốn và theo dõi các lần truy cập tiếp theo.
10. Ghi kết luận, owner, hành động khắc phục và review quyền liên quan.

Audit event chỉ ra ai/credential nào đã tạo role binding; approval và pipeline record cho biết thay đổi có được duyệt; secret access log cho biết quyền mới có được sử dụng. Kết hợp các nguồn giúp xác định cả thay đổi lẫn tác động.

## 15. Bằng chứng cần có trong Operational Readiness Review

ORR cần xác nhận hệ thống có thể ghi, bảo vệ, tìm kiếm và sử dụng audit log để điều tra thay đổi production.

| Bằng chứng | Điều cần xác nhận |
|---|---|
| Audit scope matrix | Nguồn, tài nguyên, hành động critical và owner |
| Event schema | Event ID, actor/effective principal, action, target, outcome, timestamp |
| Change traceability | Liên kết request, approval, commit, pipeline, artifact và deployment |
| Source coverage | IAM, control plane, CI/CD, database, secret, network và application admin |
| Collection pipeline | Agent/collector, buffer, normalization, delivery và health |
| Integrity control | Append-only/immutable, phân tách quyền và bản sao độc lập |
| Access policy | Quyền producer, investigator, administrator và export |
| Retention policy | Hot/archive, legal hold và quy trình xóa |
| Time synchronization | UTC, clock skew và event/ingestion timestamp |
| Alert/rule | Privilege change, audit disable, direct production change và source silence |
| Verification report | Kết quả test event, tamper/access, gap và restore |
| Runbook/ownership | Điều tra, bảo toàn bằng chứng, owner và escalation |

### Câu hỏi ORR

- Các hành động critical có được ghi ở mọi nguồn tạo thay đổi không?
- Audit event có đủ actor, effective identity, action, target, outcome và timestamp không?
- Có truy vết được từ change request tới trạng thái thực tế production không?
- Thao tác console, API trực tiếp và break-glass có được ghi nhận không?
- Producer hoặc admin production có thể sửa/xóa audit log không?
- Có phát hiện source ngừng gửi, event drop hoặc ingestion lag không?
- Ai có quyền truy vấn, export, thay retention và quản lý key?
- Log có tránh lưu secret hoặc dữ liệu cá nhân không cần thiết không?
- Timeline có thể dựng lại khi các hệ thống lệch thời gian không?
- Người trực đã thử điều tra một thay đổi end-to-end chưa?

Nếu không thể liên kết một thay đổi production tới actor, approval và trạng thái thực tế, ORR cần ghi nhận gap, đánh giá rủi ro và yêu cầu biện pháp giảm thiểu trước khi bàn giao.

## 16. Checklist trước khi bàn giao

Trước khi xác nhận audit logging và change traceability sẵn sàng:

- [ ] Nguồn phát thay đổi và hành động critical đã được lập danh mục.
- [ ] Audit scope có owner và trust boundary rõ ràng.
- [ ] Schema có event ID, event/ingestion time, actor, effective principal, action, target và outcome.
- [ ] Human action, automation và delegated/impersonated access được phân biệt.
- [ ] Thay đổi có before/after hoặc version/hash reference phù hợp và đã mask dữ liệu nhạy cảm.
- [ ] Change ID liên kết được approval, commit, pipeline, artifact, deployment và verification.
- [ ] Thao tác trực tiếp ngoài pipeline và break-glass có audit event.
- [ ] Audit source có buffer/retry và phát hiện gap, duplicate, parse error, ingestion lag.
- [ ] Kho audit độc lập với miền quản trị production và có kiểm soát immutable phù hợp.
- [ ] Producer không có quyền sửa/xóa event đã lưu.
- [ ] Quyền đọc, export, retention và key management được phân tách.
- [ ] Timestamp dùng chuẩn thống nhất và clock skew được theo dõi.
- [ ] Retention, archive, legal hold và deletion policy được phê duyệt.
- [ ] Alert bao phủ privileged change, audit disable và source silence.
- [ ] Runbook hướng dẫn bảo toàn và điều tra bằng chứng.
- [ ] Đã kiểm thử truy vết một thay đổi end-to-end và lưu kết quả ORR.

## Kết luận

Audit log có giá trị khi ghi được ai đã làm gì, trên tài nguyên nào, vào lúc nào, với kết quả gì và theo yêu cầu/phê duyệt nào. Khả năng truy vết thay đổi cần nối các bản ghi đó với commit, pipeline, artifact, deployment và trạng thái thực tế để phát hiện thay đổi ngoài quy trình.

Để bằng chứng đáng tin cậy, cần bảo vệ nguồn phát và pipeline, lưu audit ở miền quản trị độc lập, phân tách quyền, phát hiện khoảng trống, đồng bộ thời gian và quản lý retention. Khi người trực có thể truy vấn một thay đổi production từ yêu cầu tới kết quả, đồng thời chứng minh log không thể bị sửa/xóa âm thầm, tổ chức có cơ sở vững chắc hơn cho điều tra sự cố và quyết định Operational Readiness Review.
