# Khôi phục về trạng thái an toàn

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **khôi phục về trạng thái an toàn** (*recover to a secure state*) khác gì với chỉ khởi động lại service, phục hồi bản sao dữ liệu hoặc đạt trạng thái “healthy” trên dashboard.
- Xác định **security invariants** phải còn đúng sau lỗi: không cấp quyền ngoài ý muốn, không lộ dữ liệu chéo tenant, không thực thi giao dịch hai lần, không tin dữ liệu hay credential đã bị chiếm và không mở các đường truy cập chưa được kiểm chứng.
- Thiết kế **trạng thái an toàn theo từng loại workload**, chẳng hạn cách ly, chỉ đọc, chỉ nhận tác vụ giới hạn hoặc mở phục vụ đầy đủ, thay vì một nút “recovery completed” chung.
- Lập **sơ đồ phụ thuộc và ranh giới tin cậy** cho backup, metadata, IAM, KMS, queue, cache, audit, worker, vùng triển khai và control plane khôi phục.
- Phân biệt **rollback, roll-forward, failover, restart, backup restore, disaster recovery, incident recovery** và hiểu giới hạn của từng biện pháp.
- Đưa **RTO/RPO, độ tin cậy của backup, tính nhất quán, version/fencing, thu hồi quyền và bằng chứng audit** vào quyết định kiến trúc.
- Xây runbook **cô lập → đánh giá nguồn tin cậy → phục hồi có kiểm chứng → tái xác nhận quyền và dữ liệu → mở lại có kiểm soát → theo dõi**.
- Thiết kế và kiểm thử các trường hợp như split-brain, credential compromise, backup poisoning, replay job, stale authorization cache, DB rollback và lỗi audit.
- Đánh giá hiệu quả phục hồi thông qua **kiểm thử dương/âm, fault injection, game day, diễn tập và checklist**, không chỉ bằng thời gian service online trở lại.

## 1. “Khôi phục về trạng thái an toàn” nghĩa là gì?

Trong thiết kế hệ thống an toàn, **resilience** là khả năng chịu lỗi, duy trì chức năng thiết yếu hoặc suy giảm có kiểm soát. **Recovery** là khả năng đưa hệ thống từ trạng thái bị lỗi, bị gián đoạn hoặc bị xâm phạm về một trạng thái **có thể vận hành theo những bất biến được chấp nhận**.

Một hệ thống **không thật sự được khôi phục an toàn** chỉ vì:

- Pod đã chạy lại.
- Load balancer trả HTTP 200.
- Database kết nối được.
- Backup restore thành công về mặt lệnh.
- Worker queue đã tiếp tục tiêu thụ message.
- Người dùng có thể đăng nhập.
- Đèn trạng thái chuyển từ đỏ sang xanh.

Những dấu hiệu đó chứng minh **một phần khả dụng**, không chứng minh cấu hình quyền, dữ liệu, audit và trạng thái giao dịch đã đúng.

> **Định nghĩa thao tác:** Khôi phục về trạng thái an toàn là quá trình đưa hệ thống về **trạng thái hoạt động được xác minh** mà tại đó các điều kiện bảo mật trọng yếu vẫn được thực thi, các nguồn bị nghi ngờ được cách ly hoặc tái tạo, và phần chức năng được mở lại **không vượt quá mức có đủ bằng chứng để tin cậy**.

### Ví dụ trực quan

Một dịch vụ thanh toán vừa được khởi động lại sau sự cố. Database đã lên, API báo `healthy`, nhưng cache quyền chứa quyết định `ALLOW` cũ, một worker trước đó có thể tiếp tục xử lý message, và khóa API bị nghi lộ vẫn còn hiệu lực. Khi đó **availability có thể đã tăng**, còn **mức an toàn chưa được phục hồi**.

Ngược lại, nếu hệ thống xác minh được dữ liệu không bị sai lệch và quyền đọc vẫn hoạt động, nhưng chưa bảo đảm tính duy nhất của tác vụ ghi, **read-only mode** có thể là trạng thái tạm phù hợp hơn full-service mode. Điều này còn tùy chính sách và kiểu dữ liệu.

## 2. Ba thuộc tính cần bảo vệ cùng lúc

| Thuộc tính | Câu hỏi khi phục hồi | Ví dụ lỗi nếu bỏ qua |
| --- | --- | --- |
| **Confidentiality** | Ai có thể xem/giải mã dữ liệu sau restore? | Bản backup được restore vào bucket/public namespace hoặc role quá rộng |
| **Integrity** | Dữ liệu, trạng thái, policy và quyết định đã còn đúng không? | Restore trạng thái giao dịch cũ rồi xử lý lại chuyển tiền |
| **Availability** | Hệ thống có phục vụ đúng phần chức năng cần thiết và chịu được lỗi tiếp theo không? | Một node lỗi khiến toàn bộ dịch vụ bị chặn vô thời hạn |

**Bài học:** không được tối ưu thời gian mở service bằng cách đánh đổi quyền truy cập hoặc tính toàn vẹn một cách ngầm định. Đồng thời, không biến “fail secure” thành “tắt tất cả mãi mãi”: trạng thái an toàn cũng cần **kế hoạch phục hồi có kiểm chứng và cấp độ phục vụ rõ ràng**.

### Security recovery khác operational recovery

| Chỉ số/kết quả | Operational recovery | Security recovery |
| --- | --- | --- |
| Health | Process, route, dependency có thể hoạt động | Authn/authz, key, policy và nguồn dữ liệu đã được kiểm chứng |
| Restore | Backup đã nạp vào store | Backup không bị sửa/mã độc và vẫn phù hợp owner/tenant/version |
| Failover | Traffic chuyển sang replica khác | Replica mới không phải writer cũ hoặc có quyền quá mức |
| Session | Login hoạt động | Credential bị lộ/thu hồi không tự sống lại |
| Queue | Consumer chạy lại | Message replay không tạo tác vụ trái quyền/hai lần |
| Audit | Log agent kết nối | Có bằng chứng đầy đủ về thao tác nhạy cảm trong giai đoạn sự cố |
| Completion | SLO giảm lỗi | Security invariants và điều kiện mở lại được nghiệm thu |

## 3. Phân biệt các cơ chế phục hồi

- **Restart:** khởi động lại process/container. Không xử lý dữ liệu bị sửa, credential bị lộ hoặc policy sai.
- **Retry:** thử lại một hoạt động tạm thất bại. Cần deadline, backoff và idempotency; không phải phương án phục hồi mọi lỗi.
- **Rollback:** chuyển mã/cấu hình/dữ liệu về một phiên bản hoặc state cũ có kiểm soát. Có thể phục hồi một lỗi triển khai, nhưng **state cũ có thể chứa lỗ hổng hoặc quyền đã bị thu hồi**.
- **Roll-forward:** triển khai bản vá hoặc cập nhật trạng thái mới để sửa hỏng mà không quay dữ liệu về cũ; thích hợp khi rollback gây mất tính nhất quán.
- **Failover:** chuyển vai trò sang instance/region dự phòng. Phải ngăn **split-brain** và writer cũ tiếp tục ghi.
- **Restore from backup:** đưa dữ liệu từ một điểm lưu trước vào hệ thống. Cần xác minh backup, schema, key và các giao dịch xảy ra sau điểm khôi phục.
- **Disaster recovery (DR):** khôi phục chức năng sau sự cố quy mô lớn như mất region, data center hoặc hạ tầng.
- **Security incident recovery:** khôi phục sau xâm nhập, ransomware, credential compromise, tampering hoặc lạm dụng quyền. Có thể cần **thay nguồn tin cậy**, không chỉ quay về bản sao cũ.
- **Reconciliation:** đối chiếu state giữa các thành phần và sửa khác biệt bằng thủ tục có quyền, có bằng chứng.
- **Compensation:** thực hiện thao tác nghiệp vụ bù có kiểm soát khi không thể rollback nguyên tử; không được “xóa dòng” để che một giao dịch đã diễn ra.

**Không có phương án duy nhất cho mọi lỗi.** Một tiến trình crash thông thường và một sự cố có khả năng attacker giữ quyền admin cần chiến lược rất khác.

## 4. Bắt đầu từ threat model và danh mục tài sản

Sự cố cần khôi phục có thể bắt nguồn từ lỗi kỹ thuật hoặc hành vi đối kháng:

| Nguồn sự cố | Kịch bản | Câu hỏi an toàn |
| --- | --- | --- |
| Process crash | Worker dừng giữa lúc tạo export | Có job/output bị ghi một nửa hoặc được retry trùng không? |
| Dependency outage | DB/KMS/IdP không đáp ứng | Hệ thống có bypass authorization hoặc dùng key không hợp lệ không? |
| Deploy lỗi | Chính sách mới vô tình mở quyền | Rollback có đưa lại policy đúng và không hồi sinh quyền cũ không? |
| Data corruption | Metadata owner/tenant bị đổi | Restore có phát hiện sai lệch và cách ly dữ liệu không? |
| Ransomware | Storage hoặc backup bị mã hóa trái phép | Bản sao nào vẫn đáng tin, ai còn quyền vào backup? |
| Credential compromise | Token của service bị lấy | Khôi phục có thu hồi credential và đường assume-role không? |
| Malware/persistence | Image hoặc startup script bị cài mã độc | Restart có tiếp tục chạy artifact bị chiếm không? |
| Split-brain | Hai region cùng nhận mình là primary | Làm sao bảo đảm chỉ một writer có quyền ghi? |
| Queue replay | Message cũ được redrive | Có phát grant/ghi tiền/xuất dữ liệu trái quyền không? |
| Backup poisoning | Backup chứa policy/data bị attacker sửa | Nguồn nào xác thực backup trước restore? |
| Audit loss | Collector gián đoạn hoặc bị xóa | Có thể truy lại thay đổi đặc quyền và đánh giá khoảng trống không? |
| Resource exhaustion | Client flood làm queue đầy | Đường phục hồi có bị kéo sập cùng dependency không? |
| Insider/operator error | Restore nhầm tenant hoặc môi trường | Quyền phê duyệt/đối chiếu nào chặn lỗi? |

### Các tài sản và nguồn đáng tin

- **Identity/IAM:** principal, service identity, role, policy, session, token và trust anchor.
- **Dữ liệu nghiệp vụ:** bản ghi gốc, immutable/event log, version, owner và tenant.
- **Metadata bảo mật:** ACL, consent, share grant, classification, tenant membership.
- **Credential/key:** khóa mã hóa, signing key, certificate, secret phiên bản cũ/mới.
- **Job/transaction state:** idempotency key, ledger, outbox, message ID, lease/fencing.
- **Runtime:** image, dependency, startup config, VM/container/pod, network policy.
- **Hạ tầng lưu:** DB, object storage, replicas, snapshots, backup, index và cache.
- **Audit và điều khiển:** event sink, change approval, runbook, control plane và người có thẩm quyền mở lại.

**Một bản backup không tự trở thành nguồn tin cậy** chỉ vì nó nằm ở nơi lưu riêng. Cần xem ai có thể sửa, tạo hoặc xóa nó, và bằng chứng độc lập nào xác thực nội dung.

## 5. Ranh giới tin cậy của quá trình phục hồi

```mermaid
flowchart TD
    I["Sự cố: lỗi hoặc nghi xâm nhập"] --> C["Incident commander / approved recovery authority"]
    C --> ISO["Cô lập entry points, writer và credential có nguy cơ"]
    ISO --> INV["Inventory: dữ liệu, IAM, policy, backups, jobs, audit"]
    INV --> E{"Nguồn và bằng chứng đủ tin cậy?"}
    E -->|"Không"| Q["Quarantine + điều tra + rebuild nguồn sạch"]
    E -->|"Có"| P["Khôi phục trong vùng cách ly"]
    Q --> P
    P --> V["Kiểm tra integrity + quyền + khóa + giao dịch"]
    V --> G{"Security invariants PASS?"}
    G -->|"Không / UNKNOWN"| Q
    G -->|"Có"| S["Mở phục vụ giới hạn theo approval"]
    S --> M["Quan sát + canary + reconciliation"]
    M --> F{"Tiêu chí phục vụ đầy đủ PASS?"}
    F -->|"Chưa"| S
    F -->|"Có"| N["Normal operation có kiểm soát"]
    N --> A["Post-incident review + cập nhật runbook"]
```

Sơ đồ minh họa **đường quyết định**, không phải kịch bản tự động chạy mọi incident. Các gate phải dùng **bằng chứng từ nguồn đã xác minh**, không được chỉ dựa vào flag `recoveryApproved=true` trong request hoặc file do attacker kiểm soát.

### Những biên giới thường bị bỏ sót

- **Backup store → production DB:** dữ liệu có thể bị hỏng hoặc không phù hợp schema/policy hiện hành.
- **Control plane → runtime:** người có thể sửa Deployment/Image/IAM có thể tái chiếm hệ thống sau restart.
- **Old region → new primary:** writer cũ vẫn có lease hoặc network path để ghi.
- **Key store → restored data:** khóa có thể thiếu, bị lộ hoặc đã bị thu hồi.
- **Job queue → recovery worker:** message có thể lặp, bị sửa hoặc quá hạn.
- **Identity provider → restored sessions:** state cũ có thể hồi sinh credential đã vô hiệu hóa.
- **Observability → incident team:** thiếu event không đồng nghĩa không có hành động trái phép.
- **Support/debug → production:** công cụ khôi phục có thể mang đặc quyền cao hơn workload thường.

## 6. Định nghĩa “trạng thái an toàn” bằng invariant

**Không thể phục hồi an toàn khi chưa biết điều kiện nào phải luôn đúng.** Trạng thái cần được mô tả theo từng luồng dữ liệu và khả năng tác động.

### Bộ invariant mẫu cho SaaS hóa đơn đa tenant

```text
S1 — Verified authority:
  Chỉ principal/workload được xác minh theo issuer/trust anchor hợp lệ
  mới được sử dụng API và control plane nhạy cảm.

S2 — Object authorization:
  User/worker chỉ truy cập hóa đơn khi ALLOW đúng
  principal + action + resource + tenant + context.

S3 — Tenant integrity:
  Owner, tenant, classification và grant metadata có nguồn
  server đáng tin; không bị thay bằng giá trị từ request/queue.

S4 — No unverified publication:
  Artifact chưa kiểm tra/khôi phục, staging, quarantine và
  dữ liệu bị nghi sai lệch không được phát như dữ liệu hợp lệ.

S5 — Single effective writer:
  Chỉ thế hệ writer có lease/fencing hợp lệ được commit thay đổi.

S6 — Idempotent recovery:
  Retry/replay không tạo thanh toán, grant hoặc export trùng
  vượt hợp đồng nghiệp vụ.

S7 — Revocation preserved:
  Credential/role/grant đã bị thu hồi không tự sống lại sau restore.

S8 — Evidence:
  Thay đổi đặc quyền và thao tác phục hồi có audit bền vững theo policy,
  không chứa raw secret/PII không cần thiết.

S9 — Data validity:
  Backup, schema, index, cache và transaction state có kiểm tra
  nhất quán trước khi trở thành nguồn phục vụ.

S10 — Bounded impact:
  Khôi phục không làm quá tải dependency hoặc mở quyền tạm
  vượt phạm vi được duyệt.
```

### Phân biệt safety và liveness

- **Safety:** không có điều tồi tệ bị cho phép xảy ra, ví dụ không thanh toán hai lần, không đọc hóa đơn trái quyền.
- **Liveness:** hoạt động hợp lệ có cơ hội hoàn tất trở lại, ví dụ hóa đơn đã được cấp quyền có thể tải sau phục hồi.

Trong incident, **safety thường là điều kiện tiên quyết để mở lại**. Nhưng cần một quy trình giải quyết `UNKNOWN` và khả năng dần tăng mức phục vụ; nếu không, hệ thống có thể bị kẹt vĩnh viễn trong chế độ cách ly.

### Safe state khác nhau giữa các hệ thống

| Hệ thống | Trạng thái tạm có thể an toàn | Khi nào không đủ? |
| --- | --- | --- |
| Trang tin công khai | Phục vụ cache nội dung đã duyệt | Cache bị sửa hoặc chứa dữ liệu riêng |
| SaaS hóa đơn | Chỉ đọc tài liệu đã xác minh quyền, tắt export mới | Identity/policy hoặc metadata tenant chưa đáng tin |
| Thanh toán | Tạm dừng lệnh mới, đối soát ledger và idempotency | Ledger chưa xác định giao dịch nào đã commit |
| Cấp quyền/IAM | Đóng chức năng grant, giữ revoke thiết yếu có kiểm soát | Control plane vẫn bị attacker nắm quyền |
| KMS/signing | Từ chối ký mới cho đến khi khóa và policy rõ | Secret đã bị lộ, vẫn còn quyền sử dụng |
| Job queue | Tạm ngừng consumer, giữ message không xử lý | Queue chứa payload trái quyền hoặc đã bị sửa |
| Emergency response | Đường điều khiển tối thiểu có audit/break-glass | Không có identity đáng tin hoặc approval |

**Không phải read-only luôn an toàn.** Nếu không thể xác minh quyền đọc hoặc dữ liệu đã bị poisoning, cần cách ly cả đường đọc. Nếu một hoạt động revoke đặc biệt quan trọng, cấm mọi write vô thời hạn cũng có thể tạo rủi ro; hãy thiết kế **đường revoke khẩn cấp có phạm vi, kiểm soát và bằng chứng**.

## 7. Thang mức hoạt động sau sự cố

Một mô hình hữu ích là phân biệt các mức thay vì chỉ có boolean `recovered`.

| Chế độ | Chức năng | Điều kiện vào | Điều kiện thoát |
| --- | --- | --- | --- |
| **ISOLATED** | Cách ly, giữ chứng cứ, không phục vụ dữ liệu nhạy cảm | Chưa xác minh identity, policy, integrity hoặc nguồn phục hồi | Nguồn tin cậy và boundary cơ bản đã được xác minh |
| **VERIFIED_READ_ONLY** | Đọc phần tài nguyên có nguồn và quyền đã kiểm tra | Dữ liệu/authorization đủ tin; write chưa đủ an toàn | Giao dịch ghi, audit và dependency đã được kiểm tra |
| **LIMITED_OPERATIONS** | Cho phép tập action nhỏ được duyệt, hạn chế tải | Gate chức năng và runbook hợp lệ | E2E, reconciliation, giám sát đạt tiêu chí |
| **NORMAL** | Phục vụ đầy đủ theo policy | Tất cả invariant và các điều kiện release PASS | Có sự cố/tín hiệu bất thường mới |
| **QUARANTINED_RESOURCE** | Không phục vụ một tài sản/tenant/job | Phát hiện nghi vấn integrity hoặc compromise | Điều tra/phục hồi riêng tài sản kết thúc |

**Các mode có thể áp dụng theo tenant, resource, workload hoặc action**, không nhất thiết khóa toàn hệ thống nếu có thể cô lập đúng scope. Tuy nhiên việc cô lập phạm vi nhỏ chỉ an toàn khi hạ tầng thực sự thực thi phân vùng đó.

```mermaid
stateDiagram-v2
    [*] --> ISOLATED: Sự cố hoặc nghi xâm nhập
    ISOLATED --> VERIFIED_READ_ONLY: Verify identity + data + authz
    VERIFIED_READ_ONLY --> LIMITED_OPERATIONS: Verify write + audit + approval
    LIMITED_OPERATIONS --> NORMAL: Smoke / negative tests + monitoring
    NORMAL --> ISOLATED: Invariant critical FAIL
    LIMITED_OPERATIONS --> ISOLATED: Nghi compromise / mất trust
    VERIFIED_READ_ONLY --> ISOLATED: Dữ liệu/policy không còn tin cậy
    LIMITED_OPERATIONS --> VERIFIED_READ_ONLY: Downstream lỗi nhưng read vẫn an toàn
```

**Hạ cấp cũng quan trọng như nâng cấp**: khi hệ thống phát hiện corruption hoặc mất policy, cần có cách thu hẹp chức năng ngay, không chỉ thủ tục mở phục vụ sau incident.

## 8. Đặt RTO, RPO cùng tiêu chí bảo mật

Hai chỉ số phổ biến trong DR:

- **Recovery Time Objective (RTO):** mục tiêu thời gian khôi phục chức năng theo phạm vi được xác định.
- **Recovery Point Objective (RPO):** mức mất dữ liệu theo thời gian mà nghiệp vụ chấp nhận sau khi khôi phục.

Chúng là **mục tiêu**, không tự là kết quả thực tế. Cần đo **actual recovery time và actual data loss** qua diễn tập/sự cố.

### Ví dụ

```text
Hóa đơn:
  RTO mục tiêu: 2 giờ
  RPO mục tiêu: 15 phút

Quyền truy cập:
  Không được cho grant/credential đã thu hồi sống lại
  chỉ vì backup cũ hơn 15 phút.

Thanh toán:
  Không được tạo payment thứ hai cho cùng idempotency key
  dù một số sự kiện ledger đến chậm.

Audit:
  Phải xác định được khoảng mất evidence và cơ chế đối soát
  cho thao tác đặc quyền.
```

Các giá trị chỉ là **ví dụ thảo luận**, không phải khuyến nghị chung.

### “Security RPO” cần mô tả bằng invariant

RPO 15 phút không có nghĩa được phép **mất 15 phút lịch sử thu hồi quyền** mà không xử lý. Các lớp state khác nhau có nghĩa vụ khác nhau:

| State | Có thể chấp nhận restore cũ không? | Cần xử lý |
| --- | --- | --- |
| Dữ liệu nghiệp vụ chỉnh sửa thường | Có thể theo RPO đã duyệt | Đối soát bản ghi và giao dịch mới hơn backup |
| Role/ACL/grant revocation | Thường cần bảo toàn hiệu lực bảo mật | Phát lại/reconcile revocation từ nguồn độc lập |
| Payment ledger/idempotency | Phải tránh lặp và mất giao dịch | Ledger có thẩm quyền, reconcile provider/outbox |
| Signing keys/credential | Không thể coi backup cũ là nguồn hợp lệ tuyệt đối | Kiểm kê compromised/revoked versions, rotate |
| Audit thay đổi quyền | Cần evidence phù hợp policy | Bản ghi độc lập, xác định gap rõ ràng |
| Cache/derived index | Thường có thể tái tạo | Không phục vụ khi chưa rebuild/verify scope |

**Điều kiện nghiệm thu:** RTO/RPO phải gắn với **hệ quả bảo mật**: thời điểm hệ thống online nhưng cho phép token bị thu hồi vẫn là **thất bại phục hồi**, dù SLA uptime có vẻ đạt.

## 9. Thứ tự chuẩn: containment → trust → restore → verify → release

Một quy trình khôi phục có thể triển khai theo các pha sau.

### Pha 1 — Xác định phạm vi và cô lập

- Tuyên bố incident và kích hoạt người có thẩm quyền.
- Xác định loại lỗi: outage, corruption, privilege drift, compromise hay chưa rõ.
- Chặn các **đường ghi nguy hiểm** hoặc nguồn traffic đang khai thác; phân vùng tài sản bị nghi.
- Thu hồi/giới hạn credential rủi ro theo tình huống, nhưng xem ảnh hưởng tới điều tra và tính khả dụng.
- Bảo vệ backup, log, evidence, snapshot quan trọng; tránh xóa chứng cứ trái quy trình.
- Ngừng consumer/cron/retry có khả năng tạo thêm side effect; không để worker cũ tiếp tục ghi sau failover.
- Ghi thời điểm và quyết định cô lập bằng danh tính human/workload đã được xác minh.

**Không nhất thiết tắt toàn bộ hệ thống.** Cô lập là **giảm bề mặt tác động** theo threat model; nếu dữ liệu một tenant bị nghi, cách ly riêng tenant có thể thích hợp khi có ranh giới enforce thật.

### Pha 2 — Xác minh nguồn phục hồi

- Chọn backup/snapshot/event log/replica đã được kiểm soát và đánh giá tin cậy.
- Kiểm tra provenance, checksum/signature/manifest, owner, thời điểm tạo và retention.
- Xác định **mốc trước khi bị compromise** nếu incident có yếu tố đối kháng; backup mới nhất chưa chắc sạch nhất.
- Xác định transaction và policy changes xảy ra sau snapshot.
- Kiểm tra image, IaC, IAM policy, IdP issuer/trust anchor, key KMS, secrets.
- Xác minh control plane phục hồi và tài khoản người vận hành không dùng lại credential bị nghi lộ.

### Pha 3 — Khôi phục trong môi trường có ranh giới

- Restore vào vùng cách ly hoặc staging kiểm soát, **không trực tiếp publish** dữ liệu ngay.
- Xác minh schema/data invariants và security metadata: owner, tenant, ACL, classification.
- Đối soát dữ liệu đã commit sau recovery point qua nguồn có thẩm quyền.
- Giữ queue paused hoặc với consumer giới hạn cho tới khi job state/idempotency rõ.
- Dọn/rebuild cache, search index và artifact dẫn xuất từ dữ liệu nghi hỏng.
- Không mount backup của production sang môi trường test có quyền yếu để “kiểm tra nhanh”.

### Pha 4 — Tái xác nhận danh tính và quyền

- Kiểm tra issuer, key trust chain, workload identity, service account, IAM/RBAC.
- Thu hồi credential/grant/token bị lộ hoặc bị vô hiệu hóa trong khoảng backup có thể không bao phủ.
- Kiểm tra policy deny-by-default và quyền thực tế trên DB, storage, KMS, queue.
- Xác nhận chỉ **writer generation hợp lệ** được phép ghi; writer cũ đã bị fence.
- Xác nhận audit của thao tác đặc quyền được ghi đúng theo độ bền yêu cầu.

### Pha 5 — Mở lại theo gate và theo dõi

- Chạy test quyền và dữ liệu trên các đường REST/preview/export/storage/queue.
- Mở một phạm vi nhỏ, kiểm tra tỷ lệ lỗi/latency/side effects và event bảo mật.
- Giữ rate limits, concurrency caps và rollback controls; tránh cache stale.
- Chỉ mở NORMAL sau khi tiêu chí bảo mật và SLO trong phạm vi được duyệt đạt.
- Định nghĩa điều kiện **hạ cấp hoặc cách ly lại** nếu phát hiện vi phạm.

### Pha 6 — Hậu kiểm

- Đối soát sự kiện, xác định dữ liệu/giao dịch có thể mất hoặc lặp.
- Ghi residual risks, uncertainty, owner và deadline.
- Cập nhật backup policy, runbook, tests, alerts, quyền và dependency map.
- Diễn tập lại tình huống khiến quá trình phục hồi sai.

## 10. Không phục hồi từ một nguồn đã bị mất tin cậy

Khi có dấu hiệu attacker kiểm soát host, container image, secret store, IAM hoặc CI/CD, cần phân biệt:

- **Nguồn dữ liệu phục hồi đáng tin:** backup được bảo vệ và kiểm chứng.
- **Môi trường chạy đáng tin:** image/dependency/config đã rà soát.
- **Danh tính đang thực thi đáng tin:** service account, workload token và credentials có provenance.
- **Cơ chế ra quyết định đáng tin:** policy, revocation, approval và issuer không bị sửa.
- **Bằng chứng đáng tin:** audit/backup manifest không chỉ do bên bị nghi compromise tự xác nhận.

**Restart một image bị cài mã độc có thể khôi phục persistence của attacker**, không phải trạng thái an toàn.

### Mẫu khôi phục sau nghi compromise

```text
Unsafe:
  compromised host -> restart same host -> mount same secrets -> enable all traffic

Safer target:
  isolate compromised environment
  -> preserve incident evidence by policy
  -> provision clean verified runtime and trust anchors
  -> rotate/revoke compromised identities
  -> verify backup and security state
  -> restore data in controlled isolation
  -> test negative security paths
  -> gradual traffic release
```

Đây là **mẫu quyết định**, không phải quy trình forensic chi tiết. Với điều tra đang diễn ra, việc thay đổi host/secret/backup cần phối hợp người có thẩm quyền và chính sách giữ chứng cứ.

## 11. Backup đáng tin phải được kiểm tra như thế nào?

Một restore được gọi là “thành công” cần hơn một kết quả `command exit code 0`.

### Kiểm tra trước khi sử dụng

| Thuộc tính | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Nguồn gốc** | Ai tạo backup, bằng identity nào, ở môi trường nào? | Manifest, job/producer identity, change record |
| **Tính toàn vẹn** | Nội dung bị thay đổi ngoài ý định không? | Checksum/signature/MAC từ trust chain phù hợp |
| **Tính nhất quán** | DB/volume chụp cùng một điểm giao dịch hợp lệ không? | Snapshot type, WAL/log position, transaction markers |
| **Thời điểm** | Backup thuộc thời điểm nào, trước/sau sự cố? | Timestamp từ nguồn có thẩm quyền và điều tra timeline |
| **Mã hóa và khóa** | Có thể giải mã an toàn mà không dùng khóa bị nghi lộ? | KMS key status, access history, rotation plan |
| **Ownership/scope** | Backup chứa những tenant, object/version nào? | Manifest/inventory, metadata |
| **Schema** | App hiện tại đọc và enforce policy trên schema cũ đúng không? | Migration compatibility tests |
| **Khả năng restore** | Đã thử khôi phục thực tế, không chỉ tạo backup? | Restore drill và test dữ liệu |
| **Bảo vệ backup** | Attacker hoặc service production có quyền sửa/xóa backup không? | IAM, immutability/retention controls |
| **Retention** | Bản sao và legal hold có tuân chính sách không? | Backup policy, lifecycle evidence |

### Checksum khác chứng nhận tính đáng tin

Một checksum tính cùng lúc với dữ liệu bị attacker sửa **chỉ chứng minh các bytes còn khớp checksum đó**. Nếu attacker cũng sửa được manifest, checksum không xác thực nguồn gốc. Có thể cần **chữ ký/MAC/anchor độc lập** hoặc ranh giới quản trị backup đáng tin, tùy threat model.

### “Immutable backup” không có nghĩa mọi người đều mất quyền

Bất kỳ tính năng object lock/WORM/immutable retention nào cũng có semantics, quyền admin, vòng đời và giới hạn riêng. Phải kiểm chứng cấu hình provider thật, đường replication/restore và chính sách deletion. Không hứa backup “không thể sửa” chỉ dựa vào tên tính năng.

## 12. Recovery point: dữ liệu sau backup đã đi đâu?

Giả sử snapshot chụp lúc 10:00, outage xảy ra 10:12, hệ thống khôi phục từ 10:00. Không chỉ “mất 12 phút dữ liệu” theo nghĩa chung. Trong khoảng ấy có thể đã xảy ra:

- Thanh toán đã commit ở provider.
- Một role admin đã bị thu hồi.
- Một session đã bị vô hiệu hóa.
- Một file đã được chia sẻ và tải xuống.
- Một job export được tạo, xử lý dở hoặc hoàn thành.
- Một token ký bị rotation/compromise.
- Một dữ liệu đã bị yêu cầu xóa hoặc đánh dấu legal hold.
- Một event audit/outbox đã được phát qua queue.

### Ma trận đối soát sau recovery point

| Loại state | Nguồn đối soát | Hành vi nên thiết kế |
| --- | --- | --- |
| Payment outcome | Ledger/provider response có thẩm quyền | Không tạo lại giao dịch mù; query theo idempotency key |
| Authorization changes | IdP/IAM/policy journal và nguồn audit được bảo vệ | Phát lại revocations, kiểm tra policy revision |
| Session/token revocation | Revocation store/epoch/version authoritative | Không hồi sinh token bị thu hồi |
| Object versions | Object inventory/version history | Liên kết metadata/owner với bytes đúng version |
| Job state | Durable job store/outbox/consumer ledger | Chặn replay trái state, retry idempotent |
| Queue side effects | Outbox, provider receipts, artifact registry | Reconcile trước re-deliver |
| Backup/index/cache | Nguồn dữ liệu gốc có thẩm quyền | Rebuild derived state theo scope |
| Audit gap | Independent sink/access logs | Ghi nhận khoảng không chắc chắn, không dựng bằng chứng giả |

**Không bù “mất 12 phút” bằng cách phát lại toàn bộ request**; có request đã tạo side effect ở hệ thống ngoài mà DB mới khôi phục không còn biết. Cần idempotency, reconciliation và hợp đồng từng thao tác.

## 13. Rollback hay roll-forward: làm sao không hồi sinh lỗ hổng?

Một lần deploy lỗi có thể cho phép rollback nhanh sang phiên bản trước. Nhưng:

- Phiên bản trước có thể chứa lỗ hổng đã được vá.
- Cấu trúc dữ liệu đã được migration và không backward compatible.
- Role/policy mới đã thu hồi quyền cũ; rollback config có thể **cấp lại**.
- Credential/key đã rotation; config cũ có thể tham chiếu khóa đã bị vô hiệu hóa.
- Job hoặc event mới tạo theo schema mới cần được xử lý/đối soát.
- Một người dùng có thể đã nhận artifact/URL mới; rollback code không thu hồi bản đã phát.

### Bảng chọn chiến lược

| Trạng thái | Rollback có thể phù hợp | Roll-forward/repair phù hợp hơn |
| --- | --- | --- |
| Code mới gây lỗi render, schema không đổi | Thường dễ hơn | Khi phiên bản trước có lỗ hổng nghiêm trọng |
| DB schema migration một chiều | Có nguy cơ mất dữ liệu/sai mapping | Phát triển migration tương thích hoặc repair |
| Policy IAM mới mở quá rộng | Chỉ rollback nếu phiên bản cũ là policy được xác minh | Áp policy hẹp mới, đối soát grants |
| Payment đã phát sinh giao dịch | Không thể “undo” bằng rollback code | Reconcile/compensation nghiệp vụ |
| Khóa cũ bị compromise | Rollback key có thể khôi phục nguy cơ | Rotation/đổi trust và phát credential mới |
| Backup bị poisoning | Restore cũ không chắc sạch | Tìm điểm sạch/rebuild + đối soát |

**Quy tắc:** rollback là một **thao tác thay đổi trạng thái có đặc quyền**, phải kiểm tra policy và data invariants như mọi deployment khác. Không có “đặc quyền miễn kiểm tra” cho tác vụ khôi phục.

## 14. Đảm bảo tính nhất quán khi hệ thống có nhiều bản ghi

Một hệ thống phân tán có thể không có transaction nguyên tử giữa:

- Database nghiệp vụ;
- Object storage;
- Queue/broker;
- Provider thanh toán hoặc email;
- Cache;
- Audit sink.

Nếu một bước thành công và bước tiếp theo thất bại, hệ thống có **partial state**. Khi phục hồi, phải biết đã commit ở nguồn nào.

### Ví dụ export hóa đơn

```text
1. Job J được tạo trong DB.
2. Worker tạo ZIP R trên object storage.
3. Worker ghi artifact_ref=R vào DB.
4. API phát download grant.
5. Audit event báo hoàn tất.

Crash sau bước 2:
  R tồn tại nhưng DB chưa có artifact_ref.
Crash sau bước 4:
  Grant có thể đã được phát nhưng audit chưa hoàn tất.
```

### Invariant khôi phục

- ZIP R vẫn phải **private**, không tự được phục vụ chỉ vì tồn tại.
- Artifact chỉ trở thành downloadable khi job state/owner/version có nguồn đáng tin.
- Worker retry không tạo nhiều bản phát công khai hoặc trả dữ liệu sai quyền.
- Grant đã phát phải có lifecycle/revocation được quản lý.
- Event `COMPLETED` chỉ ghi khi đạt outcome tương ứng, không ghi trước commit.

### Các mẫu thường hữu ích

- **Transactional outbox:** ghi business state và event outbox cùng transaction DB.
- **Idempotency key:** định danh logical operation để retry không nhân tác dụng phụ.
- **Compare-and-set/version:** từ chối cập nhật state dựa trên bản cũ.
- **Saga/compensating action:** bù tác vụ đã commit ở hệ thống ngoài theo contract.
- **Reconciliation job:** đối chiếu giữa DB, object storage, provider receipts và audit.
- **Quarantine:** tạm không phát artifact khi metadata và bytes chưa khớp.

Không khẳng định *exactly-once end-to-end* chỉ vì queue có một setting hoặc relay xử lý event idempotent. Phải nêu **đơn vị exactly-once/at-least-once**, phạm vi và lỗi còn lại.

## 15. Split-brain, lease và fencing

**Split-brain** xảy ra khi hai instance/region cùng tin mình là primary hoặc đều có quyền ghi vào một tài sản. Có thể do network partition, quá hạn lease, clock skew hoặc failover không phối hợp.

```mermaid
sequenceDiagram
    participant O as Old primary A
    participant C as Coordinator
    participant N as New primary B
    participant D as Authoritative storage
    O->>C: Lease generation=7
    Note over O: A mất network/heartbeat
    C->>N: Grant lease generation=8
    N->>D: Write with fencing=8
    D-->>N: Accepted
    Note over O: A phục hồi, vẫn nghĩ mình là primary
    O->>D: Attempt write with fencing=7
    D-->>O: Rejected stale generation
```

### Fencing token làm gì?

Một **fencing token** là số/phiên bản/epoch tăng có thể dùng để ngăn writer cũ tác động khi writer mới đã nhận vai trò. Cần được **enforce tại tài nguyên nhận ghi** hoặc một lớp trung gian đáng tin.

**Chỉ kiểm tra “lease còn hạn” ở client là chưa đủ.** Worker cũ có thể bị treo lâu, trở lại sau khi lease hết hạn nhưng trước khi hiểu mình không còn quyền. Nếu storage không từ chối generation cũ, hai writer vẫn có thể ghi.

### Những điều phải thử

- Old primary bị cô lập mạng nhưng process chưa chết.
- Lease hết hạn đúng lúc write đang diễn ra.
- Failover khi một transaction chưa commit.
- Worker cũ gửi request đến object storage qua đường bypass.
- Đồng hồ hai vùng lệch.
- Coordinator failover làm mất hoặc lặp generation.
- Retry gửi lại thao tác với token cũ.
- Quorum không đủ: hệ thống có **chấp nhận giảm availability** để tránh ghi không nhất quán không?

**Không hứa “chỉ cần Redis lock” là giải quyết mọi split-brain**. Cần đánh giá lease/consistency và khả năng fencing của store thực.

## 16. Queue và worker phục hồi: replay phải được kiểm soát

Sau outage, queue có thể chứa **job cũ, job lặp, job không còn hợp lệ** hoặc DLQ cần redrive.

### Không nên

```python
# PHẢN VÍ DỤ: retry mà không kiểm tra state/quyền.
def replay_job_unsafe(message):
    target = message["storagePath"]   # Do message tự khai.
    execute_export(target)
    publish_download_link(target)
```

Một message có thể bị gửi hai lần hoặc bị sửa, và việc worker có service identity đúng **không chứng minh** job còn hợp lệ.

### Trình tự khôi phục worker

1. Dừng consumer nhạy cảm cho đến khi job store, policy và storage đủ tin cậy.
2. Lấy `job_id` server cấp; không coi raw path, tenant hay `approved=true` từ queue là nguồn quyền.
3. Đọc **job state, actor, tenant, resource scope, version, expiry và generation** từ nguồn có thẩm quyền.
4. Xác nhận quyền tại thời điểm thực thi hoặc grant còn hiệu lực theo contract.
5. Claim job bằng CAS/lease/fencing, tránh hai worker cùng có quyền side effect.
6. Kiểm tra idempotency key và các receipt đã commit ngoài DB.
7. Chạy với IAM và quota hẹp, artifact private cho đến khi publish hợp lệ.
8. Ghi kết quả/outbox có outcome đúng; đánh dấu retry/dlq theo hợp đồng.
9. Cleanup scratch có owner/generation và reconciler sau crash.
10. Redrive dần, theo dõi queue lag, error rate, side effect và fairness giữa tenant.

### Các trường hợp cần định nghĩa

| Job state khi outage | Hành vi phục hồi |
| --- | --- |
| `PENDING`, chưa claim | Có thể claim khi quyền/state vẫn hợp lệ |
| `RUNNING`, writer mất heartbeat | Không tự coi thất bại hoàn toàn; xác minh lease/fencing và receipts |
| `COMPLETED` nhưng ack queue mất | Không thực thi lại side effect, chỉ ack/reconcile |
| `FAILED_RETRYABLE` | Backoff và giới hạn lần thử, scope còn hiệu lực |
| `CANCELLED` | Không phát output hoặc khôi phục tác vụ đã hủy |
| `EXPIRED` | Không dùng lại grant/job scope chỉ vì message còn trong broker |
| `UNKNOWN` | Quarantine/đối soát trước khi replay |

## 17. Khôi phục identity, session, grants và key

Một database restore có thể hồi phục **bản ghi người dùng cũ**, nhưng chính sách quyền và trạng thái thu hồi có thể đã thay đổi sau snapshot.

### Câu hỏi bắt buộc

- Role nào đã bị thu hồi sau recovery point?
- Service identity nào bị disable hoặc bị nghi compromise?
- Session nào bị logout/revoke, token nào hết hạn?
- Certificate/issuer/trust anchor nào đã được thay?
- KMS key nào đã rotation, bị hủy hoặc bị nghi lộ?
- Share grant/signed URL nào đã hết hạn hoặc bị thu hồi?
- Ai có quyền tái tạo credential khi recovery? Quyền này được audit không?
- Nếu IdP unavailable, có fallback nào vô tình chấp nhận caller không xác minh?

### Các mẫu bảo vệ

| State | Cách làm cần cân nhắc | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Role/membership | Reconcile với nguồn IAM/IdP/policy hiện hành | Người cũ được cấp lại quyền |
| Revocation | Dùng revocation journal/epoch/version có nguồn đáng tin | Token cũ sống lại |
| Session | Từ chối session không còn xác minh được; re-authn khi cần | Session fixation/hồi sinh session |
| Signing keys | Rotation/revocation với trusted key inventory | Sử dụng khóa bị lộ |
| KMS access | Scoped IAM, kiểm tra đúng key usage | Worker đọc raw key hoặc giải mã quá phạm vi |
| Support/break-glass | Human identity, approval, thời hạn, audit | Tài khoản admin dùng chung không truy nguồn |
| Service credentials | Cấp lại ngắn hạn theo workload identity | Copy secret cũ vào môi trường sạch |

**Đừng mặc định backup identity store là “ảnh chụp quyền đúng”.** Khi quyền bị thu hồi vì incident, **quyết định mới hơn thường phải được bảo toàn**, kể cả khi dữ liệu nghiệp vụ được restore về mốc cũ.

### Mã hóa và phục hồi

Một backup được mã hóa nhưng khóa giải mã bị mất thì **không phục hồi được dữ liệu**, dù backup toàn vẹn. Ngược lại, nếu khóa đã bị nghi lộ, chỉ dùng lại nó để khởi động nhanh có thể không chấp nhận được. Cần **key recovery, access segregation, rotation và thử restore định kỳ** theo threat model.

## 18. Khôi phục IAM/RBAC, cấu hình và hạ tầng

Một cấu hình triển khai có thể được khôi phục tự động từ IaC, GitOps hoặc image registry. Nhưng “config nằm trong Git” không chứng minh nó an toàn:

- Commit/branch/release có bị attacker tác động không?
- Image digest/signature/provenance có được xác minh từ nguồn tin cậy không?
- Pipeline deploy có credential bị lộ không?
- Secret injection/volume mounts có cấp quyền ngoài nhu cầu không?
- RBAC/IAM/KMS policies có **drift** so với quyết định đã duyệt không?
- NetworkPolicy/firewall có được tái áp dụng trước khi mở service không?
- Restore có tạo bucket/DB mới với mặc định public hoặc security group rộng không?
- Bootstrap account có bị giữ active sau khôi phục không?

### Mẫu kiểm tra cấu hình

```yaml
# Dữ liệu review minh họa, KHÔNG phải Kubernetes manifest.
recovery_environment:
  image_ref: reviewed-immutable-image-digest
  deployment_config_revision: approved-config-revision
  source_provenance_verified: true
  service_identity: billing-api-prod
  network_policy_checked: true
  storage_public_access_disabled: true
  iam_scope_checked: true
  kms_key_policy_checked: true
  audit_pipeline_checked: true
  emergency_access_expires_at: approved-time
```

**Cảnh báo:** các boolean trong một YAML tự khai **không phải bằng chứng**. Gate cần dựa vào kết quả của **hệ thống kiểm tra và approver đáng tin**, liên kết version/digest và hạn hiệu lực, không chỉ vào file có thể bị sửa.

### Recovery control plane cũng cần bảo vệ

Người vận hành khôi phục thường có quyền cao hơn service bình thường. Cần **separation of duties, JIT/break-glass, MFA/phê duyệt, session audit, quyền giới hạn theo scope và thu hồi sau incident**. Một runbook cho phép `restore-admin` xóa toàn bucket hoặc tắt log không kiểm soát có thể tạo rủi ro mới.

## 19. Database recovery và migration

Một database có thể lên lại nhưng **schema, dữ liệu và policy truy vấn** không khớp.

### Các lỗi thường gặp

- Restore DB phiên bản cũ rồi khởi động app phiên bản mới không tương thích.
- Migration chạy lại hai lần gây thay dữ liệu.
- Replica trở thành primary khi chưa nhận đủ transaction hoặc WAL/CDC.
- Cột `tenant_id` hoặc owner metadata bị mất/mặc định sai.
- Row-level security hoặc DB role không được kích hoạt trong DB mới.
- Index/constraint chưa xây xong nhưng app đã đọc/ghi.
- Connection pool giữ credential cũ hoặc permission rộng.
- Một migration có quyền admin được chạy mà không audit.

### Những điểm kiểm chứng

| Kiểm tra | Bằng chứng |
| --- | --- |
| Schema compatibility | Version matrix, migration history và contract tests |
| Constraints | Unique/FK/check constraints, critical invariant queries |
| Transaction consistency | WAL/commit position, snapshot metadata |
| Tenant isolation | Cross-tenant negative queries và DB roles/RLS nếu dùng |
| Idempotency | Unique key và test replay |
| Authz metadata | So sánh ACL/owner/tenant với nguồn có thẩm quyền |
| Audit | Privileged DB actions có event phù hợp |
| Performance | Query plans, latency, DB pool và lock pressure |

**Không chạy migration sửa dữ liệu ồ ạt trong production chỉ để hết báo lỗi schema** khi chưa xác định nguồn hỏng và có đường rollback/repair đã thử. Một thao tác phục hồi có thể khiến corruption lan rộng.

## 20. Cache, search index và bản dẫn xuất sau restore

Cache và index thường có thể xây lại từ dữ liệu gốc, nhưng cũng có thể chứa **quyết định quyền hoặc nội dung khách hàng**.

### Khi nào phải vô hiệu hóa?

- Policy/role/grant version thay đổi.
- Backup metadata không khớp object storage.
- Search index vẫn chứa document đã bị xóa/thu hồi.
- Cache key không đủ tenant/principal/action/resource context.
- Artifact preview/ZIP được tạo từ data version bị nghi sai.
- Hệ thống chuyển primary/region khiến consumer dùng snapshot khác.

### Thứ tự phục hồi an toàn

```text
Authoritative metadata + object versions verified
  -> invalidate stale authorization/cache entries
  -> rebuild derived index/preview with owner+classification
  -> verify tenant-scoped search and download
  -> expose derived data only after policy checks
```

**Đừng bật search index chỉ vì index đã rebuild xong.** Một query trả snippet của tenant B cho A vẫn là lỗi confidentiality, dù dữ liệu gốc trong DB đúng.

### Tránh “xóa cache để sửa authz” như biện pháp duy nhất

Cache clear có thể loại quyết định `ALLOW` cũ, nhưng nếu API có đường sử dụng role/admin mặc định hoặc cache tự rebuild từ nguồn quyền sai, lỗi sẽ quay lại. Cần kiểm tra **nguồn policy, key và invalidation contract**.

## 21. Khôi phục dữ liệu tạm và quản lý bản sao

Trong quá trình recovery có thể có **staging files, partial ZIP, temp dump, volume snapshot, object versions, debug export và crash dump**.

| Tài sản | Rủi ro | Hướng kiểm soát |
| --- | --- | --- |
| Temp workspace của worker cũ | Lộ dữ liệu hoặc bị worker mới dùng nhầm | Owner/generation riêng, quarantine, cleanup |
| Partial artifact | Được trả client dù chưa kiểm chứng | Private state, không phát URL trước publish |
| Backup restore scratch | Mang theo data không cần vào production | Tách retention, review restore scope |
| Debug dump | PII, token hoặc key trong memory | Quyền hạn chế, redaction/retention đặc biệt |
| Object version cũ | Nội dung đã thu hồi còn được đọc | Version-aware IAM/lifecycle |
| Signed URL còn hiệu lực | Bearer grant có thể bị chia sẻ | TTL/revocation/issuer policy |
| Log/trace | Raw request/credential bị sao chép | Structured allow-list, xử lý sự cố lộ secret |
| Backup copy | Dữ liệu sống ngoài production | IAM, retention, restore policy, legal hold |

**Khôi phục dữ liệu không đồng nghĩa giữ mọi bản sao cũ**. Chỉ duy trì dữ liệu cần thiết cho nghiệp vụ/điều tra đúng chính sách, xử lý cleanup có bằng chứng và không khẳng định “tẩy sạch vật lý” nếu backend chỉ hỗ trợ xóa logic.

## 22. Audit và bằng chứng khi recovery

Sự kiện quan trọng cần liên kết:

- **Ai tuyên bố incident**, lúc nào, phạm vi nào?
- **Ai phê duyệt** cô lập, chọn backup, restore và mở lại?
- Workload/service identity nào đã tạo hoặc sửa dữ liệu trong quá trình phục hồi?
- **Backup/version/manifest nào** được dùng; kiểm chứng bằng gì?
- **Policy/IAM/key revision** nào có hiệu lực trước và sau?
- Đã có **transaction, job, token hay grant** nào cần reconcile?
- Những test nào PASS/FAIL/UNKNOWN, với artifact/result nào?
- Có **giai đoạn thiếu audit** hay nguồn evidence nào không?
- Khi mở lại, **mode/tenant/action** nào được phục vụ?
- Khi phát hiện rủi ro mới, **quyết định hạ cấp/cách ly** diễn ra thế nào?

### Event mẫu

```json
{
  "event_id": "evt-recovery-opaque-41",
  "event_type": "recovery.mode_transition",
  "occurred_at": "2026-12-03T04:20:00Z",
  "incident_ref": "inc-opaque-19",
  "actor_ref": "operator-verified-ref",
  "approver_ref": "approver-verified-ref",
  "workload_ref": "recovery-controller/prod",
  "resource_scope": "tenant-A-invoice-service",
  "from_mode": "ISOLATED",
  "to_mode": "VERIFIED_READ_ONLY",
  "evidence_bundle_ref": "evidence-opaque-991",
  "policy_revision": "recovery-p12",
  "decision": "APPROVED",
  "outcome": "TRANSITION_COMMITTED",
  "contains_raw_credentials": false
}
```

Đây là schema minh họa, không phải bằng chứng tự xác minh. Producer phải được xác thực, outcome/approval có nguồn tin cậy, event lưu bền vững theo policy và không log raw token, password, private key, dữ liệu khách hàng hoặc signed URL.

### Khi audit sink unavailable

- Hoạt động không nhạy cảm có thể tiếp tục theo degradation policy đã duyệt nếu vẫn đủ kiểm soát.
- Những thao tác **thay quyền, thay trust anchor, mở lại dữ liệu** có thể cần một bằng chứng bền vững trước khi commit.
- Có thể dùng outbox/buffer bền vững và relay, nhưng phải hiểu phạm vi atomicity và retry.
- Không báo `APPROVED`/`COMMITTED` chỉ vì API trả `200` khi sự kiện chưa có bằng chứng.
- Không dùng “SIEM đang lỗi” để bỏ authentication, authorization hoặc separation of duties.

## 23. Chuyển chế độ phục vụ theo bằng chứng đáng tin

Một **recovery gate** có thể dựa trên một tập điều kiện:

```text
Gate 1 — Identity:
  Verified issuer, principals, workloads, credential revocation

Gate 2 — Policy:
  Trusted policy revision, resource/tenant authz tests

Gate 3 — Data:
  Verified source, integrity, owner metadata, versions

Gate 4 — Single writer:
  Old writer fenced, new generation authoritative

Gate 5 — Effects:
  Payments/jobs/outbox/provider receipts reconciled

Gate 6 — Audit:
  Required durable evidence path available

Gate 7 — Dependencies:
  Critical DB/KMS/provider capacity and failure handling tested

Gate 8 — Approval:
  Authorized operators approve scope/mode based on evidence

Gate 9 — Monitoring:
  Alerts/canary tests and rollback/halt thresholds active
```

**Không phải mọi gate phải luôn chặn mọi read.** Nhưng khi một gate thiếu, cần diễn đạt chính xác **action nào vẫn có thể an toàn**. Ví dụ writer fencing có thể chưa hoàn tất mà chức năng đọc dữ liệu immutable vẫn an toàn nếu identity, policy, data và read path được xác minh.

### Nguyên tắc của quyết định

- **PASS:** có bằng chứng cụ thể và chưa hết hiệu lực.
- **FAIL:** tìm thấy vi phạm invariant; không mở chức năng bị ảnh hưởng.
- **UNKNOWN:** thiếu bằng chứng; **không tự biến thành PASS**.
- **NOT_APPLICABLE:** chỉ khi có lý do được duyệt cho chức năng cụ thể.
- **WAIVED/EXCEPTION:** nếu chính sách cho phép, phải có authority, scope, expiry và residual risk; không mặc định exception = full access.

Một “green dashboard” không đủ nếu một test chéo tenant chưa chạy được.

## 24. Python minh họa: recovery gate từ evidence đáng tin

Đoạn mã sau là **mô hình quyết định có kiểm soát**, không phải module production. Nó cố tình không cho caller tự ghi `recovered=true` để mở mọi thao tác.

### Kiểu dữ liệu và trạng thái

```python
from dataclasses import dataclass
from enum import Enum


class RecoveryMode(Enum):
    ISOLATED = "ISOLATED"
    VERIFIED_READ_ONLY = "VERIFIED_READ_ONLY"
    LIMITED_OPERATIONS = "LIMITED_OPERATIONS"
    NORMAL = "NORMAL"


@dataclass(frozen=True)
class RecoveryEvidence:
    # Các giá trị này PHẢI được lấy từ trusted verifiers/approval services.
    identity_verified: bool
    policy_verified: bool
    data_integrity_verified: bool
    source_trusted: bool
    reads_authorized: bool
    old_writer_fenced: bool
    effects_reconciled: bool
    audit_durable: bool
    dependencies_healthy: bool
    limited_release_approved: bool
    normal_release_approved: bool
    e2e_checks_passed: bool


def choose_recovery_mode(e: RecoveryEvidence) -> RecoveryMode:
    # Thiếu bằng chứng nền tảng: không phục vụ dữ liệu riêng.
    if not all((
        e.identity_verified,
        e.policy_verified,
        e.data_integrity_verified,
        e.source_trusted,
        e.reads_authorized,
    )):
        return RecoveryMode.ISOLATED

    # Read có thể được phép nếu read path được xác minh; mọi write
    # vẫn phải bị chặn cho tới khi các gate tiếp theo được đáp ứng.
    if not all((
        e.old_writer_fenced,
        e.effects_reconciled,
        e.audit_durable,
        e.dependencies_healthy,
    )):
        return RecoveryMode.VERIFIED_READ_ONLY

    # Chưa được phê duyệt chuyển sang ghi: chỉ tiếp tục read-only.
    if not e.limited_release_approved:
        return RecoveryMode.VERIFIED_READ_ONLY

    # Chưa có approval và E2E evidence cho full-service: ghi giới hạn.
    if not (e.normal_release_approved and e.e2e_checks_passed):
        return RecoveryMode.LIMITED_OPERATIONS

    return RecoveryMode.NORMAL
```

### Enforcement phải theo action

```python
def may_execute(
    mode: RecoveryMode, action: str, *, authorized: bool
) -> bool:
    if not authorized:
        return False

    if mode is RecoveryMode.ISOLATED:
        return False

    if mode is RecoveryMode.VERIFIED_READ_ONLY:
        return action in {"invoice:read", "invoice:list"}

    if mode is RecoveryMode.LIMITED_OPERATIONS:
        return action in {
            "invoice:read", "invoice:list",
            "invoice:update-draft",  # Chỉ khi workflow đã được duyệt.
        }

    # NORMAL vẫn phải thực thi authorization cho từng resource.
    return mode is RecoveryMode.NORMAL
```

### Các giới hạn không được che giấu

1. `RecoveryEvidence` chỉ là dataclass, **không xác minh chữ ký, issuer, nguồn hay TTL của bằng chứng**. Caller có thể tự tạo object với toàn `True` nếu boundary không được bảo vệ.
2. `NORMAL` trong ví dụ chỉ là mode; **không cấp quyền độc lập**. Function `may_execute` nhận `authorized` giả định đã được xác minh từ policy đáng tin. Trong production cần kiểm tra principal/action/resource/context tại điểm sử dụng.
3. Chế độ `VERIFIED_READ_ONLY` chỉ phù hợp nếu **read path** và dữ liệu đọc đã đủ tin. Nếu có dữ liệu bị poisoning hoặc policy chưa xác minh, phải `ISOLATED`.
4. `LIMITED_OPERATIONS` trong ví dụ cho phép một tập action tượng trưng; policy thật phải ràng buộc tenant, resource, version và approval của từng action, không chỉ so chuỗi.
5. Không có transaction/CAS/fencing trong đoạn mã; **chuyển mode phải được ghi và thực thi atomically** hoặc có nguồn có thẩm quyền, ngăn gateway/app nhìn state mâu thuẫn.
6. Khi evidence cũ hết hạn hoặc điều kiện đổi, hệ thống phải **hạ cấp mode**. Hàm này chưa triển khai TTL, revocation của approval hoặc monitoring tự động.
7. Không sử dụng `mode=NORMAL` từ header, queue payload hoặc biến môi trường tự khai làm source of truth.

**Giá trị giáo dục:** mô hình buộc người thiết kế gọi tên các điều kiện an toàn, thay vì khởi động API và bỏ qua authorization khi một dependency bị mất.

## 25. Orchestrator: không lấy “command success” làm hoàn thành

Một recovery controller hoặc runbook cần phối hợp nhiều hệ thống với trạng thái riêng. Ví dụ pseudocode:

```python
# PSEUDOCODE: các dịch vụ phải tự triển khai xác thực, atomicity,
# fencing, approval, policy và độ bền evidence.
def recover_tenant_scope(
    incident_id, tenant_scope, authority, verifier,
    backup_service, data_service, writer_control, audit, release
):
    approval = authority.require_incident_authority(
        incident_id, tenant_scope
    )
    audit.record_durable("recovery.started", approval.reference)

    writer_control.isolate_scope(tenant_scope)
    writer_control.fence_old_generations(tenant_scope)

    candidate = backup_service.select_candidate(
        incident_id=incident_id,
        scope=tenant_scope,
    )
    if not verifier.is_trusted_backup(candidate):
        raise RecoveryBlocked("UNTRUSTED_BACKUP")

    restored = data_service.restore_into_quarantine(
        candidate, tenant_scope
    )
    if not verifier.data_and_owner_integrity_ok(restored):
        raise RecoveryBlocked("INTEGRITY_UNKNOWN")

    if not verifier.identity_policy_revocation_ok(tenant_scope):
        raise RecoveryBlocked("AUTHORITY_NOT_VERIFIED")

    if not verifier.external_effects_reconciled(tenant_scope):
        raise RecoveryBlocked("SIDE_EFFECTS_UNRECONCILED")

    evidence = verifier.collect_evidence_bundle(tenant_scope)
    release.require_approved_mode_transition(
        incident_id=incident_id,
        scope=tenant_scope,
        evidence_ref=evidence.reference,
        requested_mode="VERIFIED_READ_ONLY",
    )
    audit.record_durable("recovery.read_mode_approved", evidence.reference)

    # Sau khi mode change được commit, data plane mới có thể
    # phục vụ những action đọc đã được xác minh.
    return evidence.reference
```

**Giới hạn:** đây không phải script tự chạy để khôi phục production. Với hệ thống thật cần state machine được lưu bền, idempotency/retry, rollback/halt, health/consistency checks, approval có thẩm quyền, timeout và reconciler cho bước đã xảy ra trước crash.

### Vì sao không gọi `release.enable_all()`?

Khi phục hồi tài sản nhạy cảm, việc chuyển từ cách ly sang **chỉ đọc** và từ chỉ đọc sang **ghi giới hạn** cần có gate riêng. Mỗi lần mở rộng scope là **một quyết định cấp khả năng** phải kiểm tra và audit, không thể suy từ việc bước trước trả success.

## 26. Kiểm thử unit cho recovery gate

Mục tiêu là kiểm tra **thiếu bất kỳ bằng chứng nền tảng nào cũng không trở thành NORMAL**.

```python
from dataclasses import replace
import pytest


def good_evidence() -> RecoveryEvidence:
    return RecoveryEvidence(
        identity_verified=True,
        policy_verified=True,
        data_integrity_verified=True,
        source_trusted=True,
        reads_authorized=True,
        old_writer_fenced=True,
        effects_reconciled=True,
        audit_durable=True,
        dependencies_healthy=True,
        limited_release_approved=True,
        normal_release_approved=True,
        e2e_checks_passed=True,
    )


@pytest.mark.parametrize("missing", [
    "identity_verified",
    "policy_verified",
    "data_integrity_verified",
    "source_trusted",
    "reads_authorized",
])
def test_missing_core_trust_is_isolated(missing):
    e = replace(good_evidence(), **{missing: False})
    assert choose_recovery_mode(e) is RecoveryMode.ISOLATED


@pytest.mark.parametrize("missing", [
    "old_writer_fenced",
    "effects_reconciled",
    "audit_durable",
    "dependencies_healthy",
])
def test_missing_write_safety_is_read_only(missing):
    e = replace(good_evidence(), **{missing: False})
    assert choose_recovery_mode(e) is RecoveryMode.VERIFIED_READ_ONLY
    assert not may_execute(
        RecoveryMode.VERIFIED_READ_ONLY,
        "invoice:grant-share",
        authorized=True,
    )


def test_missing_limited_approval_remains_read_only():
    e = replace(good_evidence(), limited_release_approved=False)
    assert choose_recovery_mode(e) is RecoveryMode.VERIFIED_READ_ONLY


def test_missing_normal_approval_never_opens_full_service():
    e = replace(good_evidence(), normal_release_approved=False)
    assert choose_recovery_mode(e) is RecoveryMode.LIMITED_OPERATIONS


def test_authorization_is_still_required_in_normal_mode():
    assert not may_execute(
        RecoveryMode.NORMAL,
        "invoice:read",
        authorized=False,
    )
```

**Giới hạn:** test chỉ chứng minh logic thuần. Một attacker có thể tạo evidence giả nếu không có **identity verifier và nguồn dữ liệu đáng tin**; E2E test phải xác minh policy, backend, IAM, backup provenance, fencing và cách enforcement áp mode tới mọi route.

## 27. Fault injection và chaos testing có kiểm soát

Diễn tập không được phá production khi chưa có phạm vi/điều kiện an toàn. Chọn sandbox, dữ liệu giả, quota và quyền có kiểm soát. Mỗi thử nghiệm phải có **rollback plan, stop condition, metrics và owner**.

### Các nhóm thử nghiệm

- **Process:** kill worker giữa DB commit và queue ack.
- **Network:** cô lập old primary nhưng vẫn để process chạy, kiểm tra fencing.
- **Storage:** delay write, trả timeout, thiếu object version, full disk.
- **Identity:** IdP/KMS không dùng được, token hết hạn, role bị thu hồi.
- **Policy:** PDP trả `DENY` hoặc `INDETERMINATE`, cache stale.
- **Data:** backup sai checksum, sai schema, tenant metadata mismatch.
- **Queue:** duplicate, replay, reorder, DLQ redrive, poison message.
- **Deployment:** image sai digest, network policy thiếu, service account quá quyền.
- **Audit:** sink bị chậm, mất ack, outbox retry, thiếu log.
- **Capacity:** recovery replay flood, cache stampede và DB overload.
- **Human process:** approver unavailable, break-glass hết hạn, handoff ca trực.

### Nguyên tắc kiểm thử fault

1. Nêu **invariant** và **failure injection point**.
2. Dùng dữ liệu test có nguồn, không đưa raw secret vào log.
3. Chụp baseline và cách đo trạng thái sau test.
4. Có người duyệt và ngưỡng dừng nếu thử trên hạ tầng gần production.
5. Kiểm tra **side effect**, không chỉ API status.
6. Ghi `PASS/FAIL/UNKNOWN` theo bằng chứng.
7. Phục hồi môi trường thử và xác minh cleanup sau drill.

Một chaos test gây lỗi mà không có **tiêu chí an toàn đo được** chỉ là tạo sự cố có kiểm soát, chưa phải bằng chứng về recovery.

## 28. Ma trận kiểm thử phục hồi an toàn

Dùng ít nhất hai tenant, actor hợp lệ/không hợp lệ, job có side effect, credential đã thu hồi và bản backup có nhiều version. Test phải có đường **được phép** lẫn **bị từ chối**.

| ID | Tình huống | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- | --- |
| REC01 | Process crash, không nghi compromise | Restart có guard, không tự mất policy | API + config |
| REC02 | Restore backup hợp lệ | Data/schema/owner/version PASS trước khi publish | Manifest + DB |
| REC03 | Backup checksum sai | Quarantine, không dùng làm nguồn production | Restore verifier |
| REC04 | Backup được tạo trong thời gian compromise | Không tự coi “mới nhất” là sạch | Incident timeline + provenance |
| REC05 | Backup restore thiếu key hợp lệ | Không mở đường giải mã bằng admin fallback | KMS + API |
| REC06 | Restore role của user đã bị thu hồi | Revocation vẫn có hiệu lực | IAM/IdP + access test |
| REC07 | Token cũ sau restore | Bị từ chối theo revocation/expiry contract | Authn + session |
| REC08 | Policy service timeout | Không cấp ALLOW mới | API + DB + storage |
| REC09 | Tenant A đọc hóa đơn B sau restore | DENY, không bytes/URL | API/storage negative test |
| REC10 | Owner/tenant metadata hỏng | Tài sản bị quarantine, không tự gán mặc định | DB/object state |
| REC11 | Old primary sống sau failover | Fencing chặn write generation cũ | Storage/transaction |
| REC12 | Hai writer cùng claim job | Tối đa một side effect hợp lệ | Job state + receipts |
| REC13 | Queue re-deliver `COMPLETED` job | Không tạo export/payment thứ hai | Idempotency + artifact |
| REC14 | Worker crash sau provider commit | Reconcile receipt, không gửi lại mù | Provider/ledger |
| REC15 | Artifact ZIP có nhưng job chưa commit | Private, không có link hợp lệ | Object ACL + API |
| REC16 | Index OCR cũ có tài liệu bị thu hồi | Không trả snippet cho caller | Search integration |
| REC17 | Cache authz còn ALLOW trước revoke | Không phục vụ dữ liệu trái quyền | Policy/cache/download |
| REC18 | Backup restore sang test quá quyền | Không thể đọc production data không được phép | IAM + environment |
| REC19 | Image đã bị thay trái phép | Không deploy từ artifact không xác minh | Image provenance |
| REC20 | Recovery operator không có approval | Không chuyển mode hoặc restore trái scope | Control plane audit |
| REC21 | Break-glass hết hạn | Không có admin access tiếp diễn | Identity/session test |
| REC22 | Audit sink outage khi role change | Tuân policy durable audit, không silent commit | DB/outbox/audit |
| REC23 | Replay log/audit duplicate | Không biến một hành động thành hai commit | Event ID/dedup |
| REC24 | Restore data khi schema không tương thích | Không mở service và ghi lỗi rõ | Migration tests |
| REC25 | KMS cũ bị nghi compromise | Key use bị giới hạn, rotation/recovery có kiểm soát | Key inventory/IAM |
| REC26 | DNS/routing chuyển primary | Không cho traffic ghi tới writer cũ | Network/fencing |
| REC27 | Recovery replay tạo tải lớn | Bounded queue/concurrency, tenant khác không bị bỏ đói | Load/worker metrics |
| REC28 | Worker dọn workspace bằng path client | Không xóa tài sản ngoài scope | Cleanup IAM |
| REC29 | Staging/public bucket default sai | Không publish dữ liệu mới khôi phục công khai | Object config |
| REC30 | Client đã tải bản bên ngoài trước revoke | Báo đúng giới hạn khả năng thu hồi | Grant lifecycle |
| REC31 | Một gate `UNKNOWN` nhưng dashboard healthy | Chưa chuyển NORMAL | Mode controller |
| REC32 | Monitoring phát hiện integrity sai sau mở giới hạn | Hạ cấp/cách ly đúng scope | State/event + API |
| REC33 | Rollback image về bản có lỗ hổng | Không cho “rollback tự động” không review | Deployment policy |
| REC34 | Concurrency test 100 requests khi mode READ_ONLY | Không có write side effect | API/DB/queue |
| REC35 | Multi-region replication chậm hơn RPO | Báo actual RPO và reconcile, không khai thành công giả | WAL/replica evidence |
| REC36 | Log/trace trong recovery chứa token giả | Không log raw credential | SIEM/APM canary |

### Given–When–Then: bốn ca then chốt

```text
Given: role export của user A đã bị thu hồi sau mốc backup.
When: identity DB được restore từ snapshot cũ.
Then: A không lấy lại được quyền export.
And: revocation journal hoặc nguồn identity có thẩm quyền được đối soát.

Given: primary cũ bị network partition nhưng process còn chạy.
When: secondary nhận vai trò writer với generation mới.
Then: mọi write mang generation cũ bị storage từ chối.
And: chỉ có một commit hợp lệ cho cùng logical operation.

Given: worker đã tạo ZIP nhưng crash trước khi commit job.
When: queue redeliver message.
Then: worker đối soát state/version và artifact private.
And: không phát URL hoặc tạo ZIP công khai trái quyền.

Given: recovery dashboard hiển thị healthy nhưng backup integrity UNKNOWN.
When: operator yêu cầu mở toàn bộ tải người dùng.
Then: gate từ chối NORMAL.
And: chỉ các tác vụ được xác minh độc lập mới có thể hoạt động nếu policy cho phép.
```

## 29. Runbook tối thiểu cho khôi phục có kiểm chứng

Một runbook tốt **có thể hành động và có điểm dừng**, không chỉ liệt kê câu lệnh.

### Trường bắt buộc

| Trường | Mục đích |
| --- | --- |
| Incident ID và severity | Liên kết sự cố/bằng chứng |
| Owner/incident commander | Ai chịu trách nhiệm quyết định |
| Scope tài sản/tenant/action | Tránh phục hồi quá rộng |
| Chỉ dấu compromise hay outage | Phân biệt chiến lược |
| Invariants và modes | Điều gì phải còn đúng |
| Recovery source/version | Backup, WAL, image, policy, keys |
| Precondition và approval | Điều kiện trước khi thao tác đặc quyền |
| Lệnh/thao tác có guard | Đúng resource ID, không arbitrary path |
| Expected evidence | Checksum, state, policy, test output |
| Failure/halt conditions | Khi nào dừng và cách ly lại |
| Audit event và retention | Giữ bằng chứng, không log secret |
| Rollback/roll-forward strategy | Xử lý khi thao tác mới làm xấu tình hình |
| Residual risk/unknown | Điều gì chưa thể chứng minh |
| Exit criteria | Khi nào chuyển mode/handover |
| Post-recovery review | Owner và mốc xử lý hệ quả |

### Quy trình đối soát từng lớp

```text
[ ] Identity và control plane có nguồn tin cậy.
[ ] Đường kết nối và writer cũ đã được kiểm soát.
[ ] Backup/snapshot/WAL có provenance và integrity.
[ ] Dữ liệu, owner, tenant, grants và schema hợp lệ.
[ ] Revocation/key/credential state đã được đối soát.
[ ] Job side effects, idempotency và queue đã xử lý nhất quán.
[ ] Cache/index/temporary artifacts được phân loại, rebuild hoặc quarantine.
[ ] Audit của thao tác phục hồi đủ theo policy, có ghi GAP nếu có.
[ ] E2E negative tests và canary pass trên đường trực tiếp/gián tiếp.
[ ] Mở lại theo scope/mode với rate/concurrency caps.
[ ] Có monitor, stop condition và người chịu trách nhiệm trực.
```

**Không chạy mọi bước “bằng tay tùy ý” dưới một tài khoản admin dùng chung.** Runbook nên gắn với tooling có identity, approver, version và audit cho thao tác đặc quyền.

## 30. Quan sát, metrics và tiêu chí thoát khỏi recovery

Một công cụ điều phối có thể báo `recovered` nhưng chưa có bằng chứng về người dùng hoặc an toàn.

### Metrics cần nhìn

- **Actual RTO/RPO** theo service/data class, so với mục tiêu.
- **Số tài sản/quyền chưa đối soát**, gồm orphan, stale grants, metadata mismatch.
- **Số job `PENDING/RUNNING/UNKNOWN`**, retries và duplicate side effects.
- **Old writer attempts bị chặn** bởi fencing.
- **Cache/index version lag**, số tài liệu chưa rebuild.
- **Authn/authz DENY/INDETERMINATE**, 401/403 sau restore và đường bypass.
- **Key rotation/revocation progress**, credential còn sử dụng phiên bản cũ.
- **Audit outbox backlog/gap**, số sự kiện thao tác đặc quyền thiếu evidence.
- **Error rate, latency P95/P99, dependency saturation**, queue lag, rate limiting.
- **Restore verification failures**, backup age/checksum/provenance.
- **Số scope/tenant đang ISOLATED/READ_ONLY/LIMITED/NORMAL**.
- **False positive của recovery gate** và khả năng vận hành đường thiết yếu.

### Không dùng metric labels chứa bí mật

Không đặt raw bearer token, password, signed URL, private file path hay nội dung hóa đơn trong log/trace/metric labels. Với ID tenant/resource, xem xét pseudonymous reference, cardinality và quyền truy vấn.

### Tiêu chí chuyển mode

Ví dụ chuyển từ `VERIFIED_READ_ONLY` sang `LIMITED_OPERATIONS` yêu cầu:

1. Identity, policy và data integrity PASS.
2. Fencing và side-effect reconciliation PASS.
3. Audit durability đáp ứng với thao tác ghi.
4. DB/queue/provider và resource budgets đạt ngưỡng đã thử.
5. Có approval hợp lệ của owner/incident authority.
6. Có negative tests cho cross-tenant, stale grant, replay và direct storage.
7. Có rollback/halt conditions và monitoring hoạt động.

**Không biến điều kiện đo lường thành hình thức:** chỉ một event “all-green” không đủ nếu các kiểm tra bên dưới chưa được chạy.

## 31. Hạ cấp khi phát hiện lỗi sau mở lại

Một quy trình recovery chưa đầy đủ nếu **chỉ biết tăng mức phục vụ**.

### Các trigger hạ cấp

- Integrity checksum/schema/tenant owner mismatch mới xuất hiện.
- Một token/role bị thu hồi vẫn cho truy cập.
- Old writer commit sau failover.
- Kết quả export chứa object trái tenant.
- Audit/transaction evidence không thể đáp ứng yêu cầu cho thao tác ghi.
- Anomalous egress hoặc secret vừa bị phát hiện lộ.
- Một dependency bắt đầu trả kết quả không xác định với tỷ lệ vượt ngưỡng.
- Worker queue replay tạo duplicate side effects.
- Capability công bố công khai ngoài phạm vi.

### Hành động hạ cấp

- **Đóng chính xác action/scope bị ảnh hưởng** khi ranh giới đủ mạnh; nếu không, mở rộng cô lập.
- Chặn side effect mới, fence writer, pause queue có nguy cơ.
- Giữ nguồn evidence cần điều tra và báo incident.
- Hủy hoặc giới hạn credential/grant khi được phê duyệt.
- Không dùng “bỏ authorization tạm” để sửa tình trạng outage.
- Hạ cấp mode bằng thao tác **atomic/versioned**, làm rõ độ trễ propagation và cache.
- Yêu cầu re-verification trước khi nâng cấp lại.

## 32. Các hiểu lầm thường gặp

**“Pod lên lại nghĩa là đã recovery.”** Không. Health của process không chứng minh data integrity, IAM, key và revocation.

**“Backup mới nhất là backup tốt nhất.”** Không nếu thời gian đó đã bị compromise, corruption hoặc ransomware.

**“Restore snapshot cũ thì mọi quyền cũng đúng như cũ.”** Sai. Những quyền đã thu hồi hoặc credential đã bị lộ sau snapshot cần được bảo toàn xử lý.

**“Read-only mode luôn an toàn.”** Không nếu dữ liệu/policy hoặc quyền đọc chưa đáng tin. Khi đó cần cách ly hoặc giới hạn phạm vi hẹp hơn.

**“Có hai replica là không thể mất dữ liệu.”** Không. Replica có thể sao chép cả corruption; replication lag và split-brain cần được quản lý.

**“Đã có distributed lock thì chỉ một writer.”** Chưa chắc. Cần xem lease timeout, fencing và tài nguyên có từ chối writer cũ không.

**“Rollback code sẽ rollback giao dịch đã gửi.”** Không với side effects bên ngoài như thanh toán/email hoặc signed URLs đã phát.

**“Queue at-least-once nên chỉ cần xử lý lại tất cả.”** Không. Retry cần idempotency, state/version, actor scope và provider receipts.

**“KMS/encrypted backup giải quyết toàn bộ phục hồi an toàn.”** Không. Backup vẫn có thể chứa sai metadata/role; khóa có thể bị lộ hoặc mất.

**“Không có audit event tức là không xảy ra hành động.”** Không. Pipeline có thể mất event hoặc đường bypass chưa được kiểm tra.

**“Các bài test thành công là đủ.”** Không. Phải có **negative tests**, kiểm tra bytes, signed URL, DB, object, IAM và giao dịch ngoài hệ thống.

**“Fail secure nghĩa là luôn chặn toàn hệ thống vô hạn.”** Không. Thiết kế cần vùng cách ly, đường thiết yếu có quyền và kế hoạch trở lại an toàn có bằng chứng.

**“Có thể mở quyền admin rộng khi đang khẩn cấp, sửa sau.”** Rất rủi ro. Break-glass cần approval, scope, TTL, audit, credential riêng và thu hồi.

**“Một script restore chạy không lỗi có nghĩa đã bảo đảm RPO.”** Không. Cần đo actual loss/lag và đối soát state phát sinh sau snapshot.

**“An toàn chỉ cần phục hồi dữ liệu; cache, log và index tự đúng.”** Sai. Các bản dẫn xuất có thể stale hoặc lộ dữ liệu chéo tenant.

## 33. ADR minh họa: recovery về trạng thái an toàn

```yaml
# ADR là tài liệu quyết định minh họa, không tự thực thi.
decision_id: ADR-RESILIENCE-RECOVERY-002
title: recover-to-verifiable-secure-state
status: proposed
scope:
  - multi-tenant-invoice-platform
  - metadata-database-and-private-storage
  - identity-and-policy
  - queue-and-export-workers
  - audit-and-backup-restore
goals:
  - preserve-confidentiality-and-integrity-before-full-release
  - meet-availability-objectives-with-safe-degraded-modes
  - preserve-revocation-and-idempotent-side-effects
invariants:
  - no-unverified-identity-or-policy-allow
  - no-cross-tenant-data-access
  - no-stale-writer-commit
  - no-duplicate-external-side-effect
  - no-publication-before-artifact-integrity-and-authz
  - no-resurrection-of-revoked-credentials
  - privileged-actions-have-durable-audit
recovery_modes:
  - ISOLATED
  - VERIFIED_READ_ONLY
  - LIMITED_OPERATIONS
  - NORMAL
decisions:
  - isolate-and-verify-source-before-restore
  - validate-backup-provenance-integrity-and-schema
  - reconcile-revocation-from-authoritative-source
  - fence-old-writers-before-new-write-admission
  - reconcile-jobs-and-external-provider-receipts
  - quarantine-derived-data-until-authorized
  - require-evidence-backed-approved-mode-transition
  - support-automatic-downgrade-on-critical-invariant-failure
verification:
  - corrupted-backup-negative-test
  - stale-revocation-after-restore-test
  - split-brain-fencing-test
  - queue-replay-idempotency-test
  - tenant-isolation-and-cache-tests
  - audit-outage-and-break-glass-tests
  - mixed-load-gradual-release-drill
residual_risks:
  - already-exfiltrated-or-downloaded-copies
  - backup-and-external-provider-evidence-gaps
  - cross-region-clock-and-replication-lag
  - privileged-operator-compromise
  - unknown-state-of-partially-completed-effects
owners:
  - security-incident-owner
  - platform-recovery-owner
  - billing-data-owner
```

Một ADR chỉ hỗ trợ review nếu có **owner, phạm vi, phương án thay thế, bằng chứng và trigger tái đánh giá**. Không coi việc merge ADR là hoàn tất restore drill hay áp policy.

## 34. Bài thực hành: phục hồi SaaS sau sự cố vùng và token lộ

**Bối cảnh:** SaaS hóa đơn có API tại hai region, PostgreSQL, object storage, Redis cache authz, queue export và KMS. Region A mất kết nối. Region B được đẩy lên primary. Tuy nhiên worker A còn chạy với token cũ; hệ thống không có fencing, chỉ dùng TTL lock. Backup DB gần nhất cũ 20 phút. Trong khoảng đó user A bị thu hồi vai trò exporter, một hóa đơn được chia sẻ sang đối tác và một payment đã được provider chấp nhận. Một API key của export worker bị nghi nằm trong log. Redis vẫn giữ `ALLOW` cũ. Đội vận hành đề xuất “restore nhanh backup, bật tất cả API rồi khắc phục sau”.

### Yêu cầu

1. **Vẽ sơ đồ tài sản và trust boundary:** clients, gateway, API, IdP, policy, DB, KMS, storage, queue, worker, audit và backup.
2. **Viết ít nhất 10 invariants** về identity, tenant, grant, writer, payment, queue, key, audit, artifact và retention.
3. **Chia sự cố thành loại lỗi:** mất region, nguy cơ split-brain, stale authz, credential leak, mất 20 phút state, partial external side effects.
4. **Định nghĩa scope cô lập ban đầu:** writer A, export worker credential, queue có nguy cơ; những read nào còn đủ bằng chứng để phục vụ?
5. **Chọn nguồn phục hồi:** backup trước compromise, WAL/ledger, IdP/revocation journal, object versions và provider receipts.
6. **Thiết kế fencing:** generation của region B, storage từ chối generation A và điều kiện mở ghi.
7. **Thiết kế replay queue:** phân loại job PENDING/RUNNING/COMPLETED/UNKNOWN, idempotency và reconcile external effects.
8. **Ngăn role bị hồi sinh:** kết hợp backup DB với revocation có nguồn thẩm quyền mới hơn, invalidation cache và token policy.
9. **Xử lý API key bị nghi lộ:** phạm vi quyền, thu hồi/rotation, kiểm tra log và các bản sao; không chỉ xóa dòng log.
10. **Lập runbook mở lại ba pha:** ISOLATED → VERIFIED_READ_ONLY → LIMITED_OPERATIONS → NORMAL, với evidence từng gate.
11. **Viết ít nhất 12 test âm**, gồm old writer, user A export sau revoke, message cũ, payment duplicate, policy timeout, cache stale, backup sai schema, credential cũ, external URL, audit outage và xóa nhầm backup.
12. **Viết ADR và risk register**, xác định RTO/RPO có căn cứ, thời gian phục hồi thực tế, rủi ro còn lại và owner.

### Gợi ý hướng giải

- **Không mở toàn bộ API** chỉ vì region B online. Trước tiên cần xác định **một writer có thẩm quyền** và quyền hiện hành.
- Backup 20 phút cũ **không được hồi sinh** exporter role của A; revocation và credential compromise phải được xử lý từ nguồn đáng tin ngoài snapshot cũ.
- Provider đã nhận payment nên không được tạo lại payment bằng replay mù; cần idempotency/provider receipt.
- Cache `ALLOW` cũ phải bị vô hiệu hóa; authorization vẫn được kiểm tra tại lúc dùng dữ liệu.
- Token export worker nghi lộ cần đánh giá rotation/revocation và **blast radius IAM**; service account quá rộng phải được siết.
- Queue chỉ truyền job ID; worker kiểm tra authoritative job state và **fencing** trước side effect.
- Artifact ở vùng staging/private cho tới khi job/owner/version/phân quyền được xác minh.
- Runbook có approval, rollback/downgrade, test quyền chéo tenant, audit bền vững và monitoring SLO.
- Chỉ tuyên bố phục hồi an toàn khi **không còn gap chưa giải quyết** trong những invariant bắt buộc; các rủi ro không thể loại bỏ phải được ghi và phê duyệt phù hợp.

## 35. Checklist phục hồi về trạng thái an toàn

- [ ] Đã xác định rõ loại sự cố: outage, corruption, misconfiguration, compromise, ransomware hay chưa rõ.
- [ ] Có danh mục tài sản, dependency, dữ liệu, identity, policy, key, job, cache, backup và audit.
- [ ] RTO/RPO có owner và được đo; biết chỉ số thời gian/dữ liệu không tự chứng minh an toàn.
- [ ] Có **security invariants** được kiểm chứng và có ưu tiên theo mức tác động.
- [ ] Safe states được xác định theo **scope/action**, không chỉ boolean `healthy`.
- [ ] Read-only chỉ mở khi identity, dữ liệu và authorization của đường đọc được xác minh.
- [ ] Có các mode ISOLATED/READ_ONLY/LIMITED/NORMAL với điều kiện chuyển/hạ cấp.
- [ ] Trong incident có authority, approval, scope, evidence và audit đáng tin.
- [ ] Nguồn khôi phục được xác minh provenance, integrity, consistency, thời điểm và retention.
- [ ] Không tự dùng backup “mới nhất” khi có thể chứa compromise/corruption.
- [ ] Khôi phục vào vùng cách ly hoặc có ranh giới đủ mạnh, không publish ngay object vừa restore.
- [ ] IaC/image/dependencies/trust anchors/service identities được xác minh, không reuse runtime bị nghi compromise.
- [ ] Role, ACL, session, share grant và revocation sau backup đã được đối soát theo nguồn hiện hành.
- [ ] Credential/key nghi lộ có kế hoạch thu hồi/rotation và kiểm soát blast radius.
- [ ] Worker/region cũ đã được **fence tại nơi thực thi ghi**, không chỉ tin lease timeout.
- [ ] Data/DB migrations, constraints, tenant owner, classification và version được kiểm tra.
- [ ] Không replay queue/job không rõ state hoặc đã `COMPLETED/EXPIRED/CANCELLED` như tác vụ mới.
- [ ] Idempotency, provider receipts, outbox và partial side effects được reconcile trước khi cho chạy lại.
- [ ] Cache authz, search index, preview/export và dữ liệu dẫn xuất stale được invalidated/rebuilt/quarantine.
- [ ] Staging/partial artifact không có public access và có cleanup theo owner/generation.
- [ ] Backup, snapshot, restore/test environment và debug dump có quyền, retention và vòng đời riêng.
- [ ] Không dùng lỗi policy/IdP/KMS/audit làm lý do bypass authn/authz hoặc mở admin fallback.
- [ ] Audit thay quyền, khôi phục dữ liệu, break-glass và mode transition có evidence bền theo policy.
- [ ] Không ghi raw token, key, private data hoặc signed URL trong log/trace phục hồi.
- [ ] Có test dương phục vụ dữ liệu hợp lệ và **test âm** cross-tenant, stale revoke, old writer, replay, backup poison.
- [ ] Test kiểm tra **DB, storage, queue, URL, cache, IAM và external effects**, không chỉ HTTP 200/503.
- [ ] Có load test/canary, rate/concurrency budgets để recovery không gây overload thứ cấp.
- [ ] Có monitoring/alert phát hiện invariant hỏng **sau khi mở lại** và đường downgrade/cách ly tức thời.
- [ ] Mọi điều kiện `UNKNOWN` có owner và thời hạn giải quyết; không tự nâng thành PASS.
- [ ] Có runbook được diễn tập với stop conditions, rollback/roll-forward và người chịu trách nhiệm.
- [ ] Có ADR, residual risk register và trigger review khi đổi region, KMS, backup, schema, policy hoặc deployment.

## Kết luận

**Khôi phục về trạng thái an toàn** không phải thao tác đưa service trở lại trạng thái chạy, mà là quá trình **khôi phục có bằng chứng những thuộc tính bảo mật cần đúng để hệ thống tiếp tục phục vụ**. Thiết kế bắt đầu bằng việc xác định **security invariants, nguồn dữ liệu và danh tính đáng tin, ranh giới phục hồi, RTO/RPO cùng giới hạn bảo mật**, rồi tổ chức **cô lập → restore có kiểm chứng → đối soát quyền, giao dịch, key và writer → mở lại từng mức → giám sát và có khả năng hạ cấp**. Cần chú trọng những lỗi đặc trưng của hệ thống phân tán: **split-brain, stale revocation, replay, partial side effect, backup poisoning và audit gaps**. Phối hợp **secure defaults, fail secure, least privilege, complete mediation, minimized sharing, defense in depth và resilience** giúp đưa hệ thống trở lại **mức khả dụng phù hợp mà không tự mở đường truy cập hoặc giao dịch trái phép khi đang khôi phục**.
